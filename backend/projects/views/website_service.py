from pathlib import Path
import warnings

from PIL import Image
from pypdf import PdfReader
from django.conf import settings
from django.db import transaction
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from rest_framework import serializers, status
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.viewsets import ModelViewSet

from projects.models_website_service import WebsiteServiceMaterial, WebsiteServiceProject, WebsiteServiceRequest
from projects.services.website_service import ProposalChanged, create_checkout_session, proposal_fingerprint, queue_website_notification, queue_website_request_owner_sms, website_checkout_available
from projects.services.website_quote import catalog, snapshot

TEMPLATES = {"contractor-showcase", "contractor-local", "contractor-premium", "restaurant-food", "restaurant-local", "restaurant-dining"}


def _validate_customer_pdf(upload):
    reader = PdfReader(upload, strict=True)
    if reader.is_encrypted or not 1 <= len(reader.pages) <= 200:
        raise ValueError("Unsupported PDF")
    root = reader.trailer.get("/Root")
    if root:
        root = root.get_object()
        if "/OpenAction" in root or "/AA" in root:
            raise ValueError("PDF actions are not allowed")
        names = root.get("/Names")
        if names:
            names = names.get_object()
            if "/JavaScript" in names or "/EmbeddedFiles" in names:
                raise ValueError("PDF scripts and attachments are not allowed")


class WebsiteServiceThrottle(UserRateThrottle):
    scope = "website_service"
    rate = "240/hour"


class MaterialSerializer(serializers.ModelSerializer):
    class Meta:
        model = WebsiteServiceMaterial
        fields = ["id", "original_name", "size", "created_at"]


class RequestSerializer(serializers.ModelSerializer):
    class Meta:
        model = WebsiteServiceRequest
        fields = ["id", "message", "status", "response", "created_at"]
        read_only_fields = ["id", "status", "response", "created_at"]


def quote_cart_enabled():
    if settings.DEPLOYMENT_ENVIRONMENT == "production":
        return settings.WEBSITE_QUOTE_CART_PRODUCTION_ENABLED
    return settings.WEBSITE_QUOTE_CART_ENABLED and settings.DEPLOYMENT_ENVIRONMENT in {"staging", "test"}


def menu_editor_quote_enabled():
    return settings.DEPLOYMENT_ENVIRONMENT in {"staging", "test"} and quote_cart_enabled()


class ProjectSerializer(serializers.ModelSerializer):
    quote_items = serializers.ListField(
        child=serializers.CharField(max_length=40), max_length=20, required=False, write_only=True,
    )
    quote_path = serializers.ChoiceField(choices=['build', 'improve'], required=False, write_only=True)
    existing_analytics = serializers.BooleanField(required=False, write_only=True)
    quote_snapshot = serializers.JSONField(read_only=True)
    materials = MaterialSerializer(many=True, read_only=True)
    requests = RequestSerializer(many=True, read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    checkout_eligible = serializers.SerializerMethodField()
    proposal_fingerprint = serializers.SerializerMethodField()

    class Meta:
        model = WebsiteServiceProject
        fields = ["id", "business_name", "business_type", "template_id", "current_website", "description", "business_locations", "services", "contact_details", "design_notes", "status", "status_label", "next_step", "preview_url", "live_url", "proposal_deliverables", "service_terms", "refund_terms", "quoted_price_cents", "proposal_sent_at", "terms_accepted_at", "payment_status", "paid_at", "final_approved_at", "checkout_eligible", "proposal_fingerprint", "created_at", "updated_at", "materials", "requests"]
        read_only_fields = ["id", "status", "next_step", "preview_url", "live_url", "proposal_deliverables", "service_terms", "refund_terms", "quoted_price_cents", "proposal_sent_at", "terms_accepted_at", "payment_status", "paid_at", "final_approved_at", "checkout_eligible", "proposal_fingerprint", "created_at", "updated_at"]

        fields += ["quote_items", "quote_path", "existing_analytics", "quote_snapshot", "proposal_pricing", "accepted_pricing", "paid_amount_cents"]
        read_only_fields += ["proposal_pricing", "accepted_pricing", "paid_amount_cents"]

    def validate(self, attrs):
        path = attrs.pop("quote_path", None)
        existing_analytics = attrs.pop("existing_analytics", None)
        if "quote_items" not in attrs:
            if path is not None or existing_analytics is not None:
                raise serializers.ValidationError({"quote_items": "Include your services when updating quote preferences."})
            if self.instance and self.instance.quote_snapshot and attrs.get("business_type", self.instance.business_type) != self.instance.business_type:
                raise serializers.ValidationError({"quote_items": "Review your quote selections before changing business type."})
            return attrs
        if not quote_cart_enabled():
            raise serializers.ValidationError({"quote_items": "The quote cart is disabled."})
        if self.instance and (self.instance.status != "brief" or self.instance.proposal_sent_at or self.instance.paid_at):
            raise serializers.ValidationError({"quote_items": "Quote selections are locked after review begins."})
        business_type = attrs.get("business_type", self.instance.business_type if self.instance else "contractor")
        selected = attrs.pop("quote_items")
        try:
            existing = self.instance.quote_snapshot if self.instance else {}
            existing_ids = set(existing.get("selected_ids", [item["id"] for item in existing.get("items", [])]))
            same_options = ((path is None or path == existing.get("path"))
                            and (existing_analytics is None or existing_analytics == existing.get("existing_analytics")))
            if (existing and same_options and business_type == self.instance.business_type
                    and len(selected) == len(existing_ids) and set(selected) == existing_ids):
                attrs["quote_snapshot"] = existing
            else:
                attrs["quote_snapshot"] = snapshot(selected, business_type, path or existing.get('path', 'build'),
                                                      existing.get('existing_analytics', False) if existing_analytics is None else existing_analytics,
                                                      menu_editor_enabled=menu_editor_quote_enabled())
        except ValueError as error:
            raise serializers.ValidationError({"quote_items": str(error)}) from error
        return attrs

    def get_proposal_fingerprint(self, obj):
        if obj.proposal_sent_at and obj.has_complete_proposal:
            return proposal_fingerprint(obj)
        return None

    def get_checkout_eligible(self, obj):
        return bool(
            website_checkout_available(obj)
            and obj.has_complete_proposal and obj.proposal_sent_at and obj.payment_status != "paid"
        )

    def validate_template_id(self, value):
        if value and value not in TEMPLATES:
            raise serializers.ValidationError("Choose a design from the template gallery.")
        return value

    def validate_business_type(self, value):
        if self.instance and value != "restaurant" and (self.instance.menu_draft or self.instance.menu_published is not None):
            raise serializers.ValidationError("Remove all draft dishes and take the menu offline before changing the business type.")
        return value


class WebsiteServiceProjectViewSet(ModelViewSet):
    permission_classes = [IsAuthenticated]
    throttle_classes = [WebsiteServiceThrottle]
    serializer_class = ProjectSerializer
    http_method_names = ["get", "post", "patch", "head", "options"]

    @action(detail=False, methods=["get"], permission_classes=[AllowAny])
    def quote_catalog(self, request):
        enabled = quote_cart_enabled()
        editor_enabled = enabled and request.user.is_authenticated and menu_editor_quote_enabled()
        return Response({"enabled": enabled, "items": catalog(menu_editor_enabled=editor_enabled) if enabled else []})

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        return super().update(request, *args, **kwargs)

    def get_queryset(self):
        # Even staff use their own customer workspace; staff administration is separate.
        queryset = WebsiteServiceProject.objects.filter(owner=self.request.user).prefetch_related("materials", "requests")
        return queryset.select_for_update() if self.action in {"update", "partial_update"} else queryset

    def perform_create(self, serializer):
        if WebsiteServiceProject.objects.filter(owner=self.request.user).count() >= 20:
            raise serializers.ValidationError({"detail": "Please contact MyHomeBro to add another website project."})
        serializer.save(owner=self.request.user)

    @action(detail=True, methods=["post"])
    def submit(self, request, pk=None):
        with transaction.atomic():
            project = get_object_or_404(self.get_queryset().select_for_update(), pk=pk)
            if project.status == "brief":
                if not project.business_locations.strip():
                    raise serializers.ValidationError({
                        "detail": "Tell us which business locations your website will serve, or enter Not sure yet."
                    })
                if not project.description.strip() or not project.contact_details.strip():
                    raise serializers.ValidationError({"detail": "Add your website goals and public business contact information before submitting."})
                if project.quote_snapshot.get("path") == "improve" and not project.current_website:
                    raise serializers.ValidationError({"detail": "Add the address of your existing website before submitting."})
                project.status = "review"
                project.save(update_fields=["status", "updated_at"])
                queue_website_notification(project, "project_submitted", "New website project submitted", "A customer submitted a website brief for review.", "staff")
                queue_website_request_owner_sms(project)
                queue_website_notification(project, "submission_confirmed", "We received your website brief", "Your brief is in review. We’ll post your proposal in your dashboard. Send us a message there if you’d like to discuss your request or next steps.", "customer")
        return Response(self.get_serializer(project).data)

    @action(detail=True, methods=["post"])
    def checkout(self, request, pk=None):
        project = self.get_object()
        try:
            session = create_checkout_session(
                project,
                terms_accepted=request.data.get("accept_terms") is True,
                accepted_fingerprint=request.data.get("proposal_fingerprint"),
            )
        except ProposalChanged as exc:
            return Response({"detail": str(exc), "code": "proposal_changed"}, status=409)
        except ValueError as exc:
            raise serializers.ValidationError({"detail": str(exc)})
        return Response({"checkout_url": session.url})

    @action(detail=True, methods=["post"], url_path="final-approval")
    def final_approval(self, request, pk=None):
        with transaction.atomic():
            project = get_object_or_404(self.get_queryset().select_for_update(), pk=pk)
            if project.payment_status != "paid":
                raise serializers.ValidationError({"detail": "Payment must be confirmed before final approval."})
            if project.status != "preview" or not project.preview_url:
                raise serializers.ValidationError({"detail": "A website preview must be available before final approval."})
            if not project.final_approved_at:
                from django.utils import timezone
                project.final_approved_at = timezone.now()
                project.next_step = "Final design approved. MyHomeBro will coordinate publication; nothing is published automatically."
                project.save(update_fields=["final_approved_at", "next_step", "updated_at"])
                queue_website_notification(project, "final_approval", "Website design approved", "The customer approved the final website design. Publication still requires a separate staff action.", "staff")
                queue_website_notification(project, "final_approval_confirmed", "Your final website approval is recorded", "Your approval is recorded. We will coordinate domain and publication details; approval did not automatically publish the site.", "customer")
        return Response(self.get_serializer(project).data)

    @action(detail=True, methods=["post"])
    def requests(self, request, pk=None):
        project = self.get_object()
        serializer = RequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(project=project)
        queue_website_notification(project, "change_request", "Website customer request received", serializer.validated_data["message"], "staff")
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def materials(self, request, pk=None):
        project = self.get_object()  # Ownership before reading the uploaded file.
        upload = request.FILES.get("file")
        if not upload or upload.size > 5 * 1024 * 1024 or upload.size == 0:
            raise serializers.ValidationError({"detail": "Choose a JPG, PNG, WebP, or PDF up to 5 MB."})
        suffix = Path(upload.name).suffix.lower()
        try:
            if suffix == ".pdf":
                _validate_customer_pdf(upload)
            elif suffix in {".jpg", ".jpeg", ".png", ".webp"}:
                with warnings.catch_warnings():
                    warnings.simplefilter("error", Image.DecompressionBombWarning)
                    image = Image.open(upload)
                    if image.format != {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".webp": "WEBP"}[suffix]:
                        raise ValueError()
                    image.verify()
            else:
                raise ValueError()
        except Exception:
            raise serializers.ValidationError({"detail": "This file is not a supported photo or PDF."})
        finally:
            upload.seek(0)
        with transaction.atomic():
            project = WebsiteServiceProject.objects.select_for_update().get(pk=project.pk)
            if project.materials.count() >= 20:
                raise serializers.ValidationError({"detail": "A project can hold up to 20 files. Contact MyHomeBro if you need to share more."})
            material = WebsiteServiceMaterial.objects.create(project=project, file=upload, original_name=Path(upload.name).name[:200], size=upload.size)
        queue_website_notification(project, "customer_upload", "Website project file uploaded", f"The customer uploaded {material.original_name}.", "staff")
        return Response(MaterialSerializer(material).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get"], url_path=r"materials/(?P<material_id>\d+)/download")
    def download(self, request, pk=None, material_id=None):
        material = get_object_or_404(WebsiteServiceMaterial, project=self.get_object(), pk=material_id)
        response = FileResponse(material.file.open("rb"), as_attachment=True, filename=material.original_name, content_type="application/octet-stream")
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response
