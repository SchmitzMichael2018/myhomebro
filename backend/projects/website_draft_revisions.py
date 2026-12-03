"""Private staff reviews and the staging worker transport."""
import base64
from datetime import timedelta
from io import BytesIO
import mimetypes
import os
from pathlib import PurePosixPath
import re
from secrets import compare_digest
from uuid import UUID
from zipfile import BadZipFile, ZipFile

from django import forms
from django.contrib import messages
from django.core import signing
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import Http404, HttpResponse, HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import Resolver404, path, resolve, reverse
from urllib.parse import urlsplit
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST, require_safe

from .models_website_service import WebsiteDraftRevision, WebsiteServiceProject

CLIENT_PREVIEW_ROUTE = "website-client-draft-file"
CLIENT_PREVIEW_SALT = "myhomebro.website-client-draft"


def client_preview_path(project_id, revision_id, access="workspace", name="index.html"):
    return reverse(f"projects:{CLIENT_PREVIEW_ROUTE}", args=[project_id, revision_id, access, name])


def shared_revision_id(project):
    if not project.preview_url:
        return None
    try:
        match = resolve(urlsplit(project.preview_url).path)
    except (Resolver404, ValueError):
        return None
    if (match.url_name == CLIENT_PREVIEW_ROUTE and match.kwargs["access"] == "workspace"
            and match.kwargs["project_id"] == project.pk):
        return match.kwargs["revision_id"]
    return None


def preview_signature(project, revision_id):
    return f"{project.pk}:{project.owner_id}:{revision_id}"


def client_preview_url(request, project):
    revision_id = shared_revision_id(project)
    if revision_id is None:
        return project.preview_url
    if not staging_enabled() or project.payment_status != "paid":
        return ""
    access = signing.TimestampSigner(salt=CLIENT_PREVIEW_SALT).sign(preview_signature(project, revision_id))
    return request.build_absolute_uri(client_preview_path(project.pk, revision_id, access))


@require_safe
def client_draft_file(request, project_id, revision_id, access, name):
    if not staging_enabled():
        raise Http404
    project = get_object_or_404(WebsiteServiceProject, pk=project_id, payment_status="paid")
    if shared_revision_id(project) != revision_id:
        raise Http404
    try:
        signature = signing.TimestampSigner(salt=CLIENT_PREVIEW_SALT).unsign(access, max_age=3600)
    except signing.BadSignature as exc:
        raise Http404 from exc
    if not compare_digest(signature, preview_signature(project, revision_id)):
        raise Http404
    if PurePosixPath(name).suffix.lower() not in STATIC_SUFFIXES:
        raise Http404
    version = get_object_or_404(project.draft_revisions, pk=revision_id, status="ready", approved_at__isnull=False)
    prefix = request.build_absolute_uri(client_preview_path(project_id, revision_id, access)).rsplit("/", 1)[0] + "/"
    return draft_asset_response(version, f"site/{name}", prefix)


MAX_BUNDLE = 6 * 1024 * 1024
STATIC_SUFFIXES = {".html", ".css", ".js", ".json", ".svg", ".png", ".jpg", ".jpeg", ".webp",
                   ".avif", ".ico", ".woff", ".woff2"}
REQUIRED = {"site/index.html", "review/qa.md"}


def validate_bundle(data):
    if len(data) > MAX_BUNDLE:
        raise ValueError("Draft archives must be 6 MB or smaller.")
    try:
        with ZipFile(BytesIO(data)) as archive:
            files = {}
            for member in archive.infolist():
                name = member.filename
                if member.is_dir():
                    continue
                path = PurePosixPath(name)
                if (not re.fullmatch(r"[A-Za-z0-9_./ -]+", name) or str(path) != name
                        or any(part.startswith(".") for part in path.parts)
                        or name in files
                        or (name != "review/qa.md" and
                            (not name.startswith("site/") or path.suffix.lower() not in STATIC_SUFFIXES))):
                    raise ValueError("The archive contains an unsupported file.")
                files[name] = member.file_size
            if len(files) > 200 or sum(files.values()) > 3 * MAX_BUNDLE:
                raise ValueError("The unpacked draft is too large.")
            if any(not files.get(name) for name in REQUIRED) or archive.testzip():
                raise ValueError("The archive needs a valid site/index.html and review/qa.md.")
    except (BadZipFile, RuntimeError, NotImplementedError, OSError) as exc:
        raise ValueError("Upload a valid draft ZIP archive.") from exc
    return data


def staging_enabled():
    return os.environ.get("WEBSITE_BUILD_AGENT_STAGING") == "1"


def draft_url(project_id):
    return reverse("admin:website-draft-workspace", args=[project_id])


def editable(project):
    return project.status in {"review", "building", "preview"} and not (
        project.final_approved_at or project.live_url
    )


def initial_draft_available(project):
    return (
        staging_enabled()
        and project.payment_status == "paid"
        and project.status in {"review", "building"}
        and not (project.final_approved_at or project.live_url or project.preview_url)
        and re.fullmatch(r"[a-z]+(?:-[a-z]+)*", project.template_id) is not None
        and not project.draft_revisions.exclude(status="failed").exists()
    )


def create_initial_draft(project, requested_by=None):
    """Called inside a transaction holding the project row lock."""
    project.draft_revisions.create(status="queued", requested_by=requested_by)
    project.status = "building"
    project.save(update_fields=["status", "updated_at"])


def queue_paid_initial_draft(project):
    if os.environ.get("WEBSITE_BUILD_AUTO_QUEUE_STAGING") == "1" and initial_draft_available(project):
        create_initial_draft(project)


class RevisionForm(forms.Form):
    prompt = forms.CharField(max_length=8000, widget=forms.Textarea(attrs={"rows": 5}))
    generate_images = forms.BooleanField(
        required=False, label="Generate illustrative images",
        help_text="Allow up to three new AI-generated images. Describe the images in your prompt.",
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if os.environ.get("WEBSITE_DRAFT_IMAGES_ENABLED") != "1":
            self.fields.pop("generate_images")


class DraftWorkspaceMixin:
    def get_draft_urls(self):
        admin_view = self.admin_site.admin_view
        return [
            path("draft-worker/claim/", claim, name="website-draft-claim"),
            path("draft-worker/<uuid:revision_id>/finish/", finish, name="website-draft-finish"),
            path("<int:project_id>/drafts/", admin_view(self.draft_workspace), name="website-draft-workspace"),
            path("<int:project_id>/drafts/<uuid:revision_id>/files/<path:name>",
                 admin_view(self.draft_file), name="website-draft-file"),
        ]

    def draft_project(self, request, project_id):
        if not staging_enabled():
            raise Http404
        project = self.get_object(request, str(project_id))
        if project is None or not self.has_view_permission(request, project):
            raise Http404
        return project

    def draft_workspace(self, request, project_id):
        project = self.draft_project(request, project_id)
        versions = project.draft_revisions.defer("bundle")
        if request.method == "GET" and "revision_status" in request.GET:
            try:
                revision_id = UUID(request.GET["revision_status"])
            except ValueError as exc:
                raise Http404 from exc
            revision = get_object_or_404(versions, pk=revision_id)
            return JsonResponse({"status": revision.status})
        current = versions.filter(status="ready", selected_at__isnull=False).order_by("-selected_at").first()
        can_change = self.has_change_permission(request, project) and editable(project)
        if request.method == "POST":
            if not can_change:
                raise PermissionDenied
            try:
                self.change_draft(request, project)
            except ValueError as exc:
                messages.error(request, str(exc))
            return redirect(draft_url(project_id))
        entries = versions.order_by("-created_at")
        pending = entries.filter(status__in=["queued", "running"]).first()
        return render(request, "admin/projects/website_drafts.html", {
            **self.admin_site.each_context(request),
            "title": f"Website drafts for {project.business_name}",
            "project": project,
            "versions": entries,
            "current": current,
            "can_change": can_change,
            "shared_revision_id": shared_revision_id(project),
            "can_build_first_draft": can_change and initial_draft_available(project),
            "pending": pending,
            "latest_revision": entries.first(),
            "form": RevisionForm(),
        })

    @transaction.atomic
    def change_draft(self, request, project):
        project = WebsiteServiceProject.objects.select_for_update().get(pk=project.pk)
        if not editable(project) or not self.has_change_permission(request, project):
            raise PermissionDenied
        versions = project.draft_revisions.defer("bundle")
        if versions.filter(status__in=["queued", "running"]).exists():
            raise ValueError("Wait for the current revision to finish.")
        action = request.POST.get("action")
        if action == "build_initial":
            if not initial_draft_available(project):
                raise ValueError("A paid staging project with a selected template and no active draft is required.")
            create_initial_draft(project, requested_by=request.user)
            messages.success(request, "First draft queued for the staging worker.")
            return
        if action == "import":
            upload = request.FILES.get("bundle")
            if versions.filter(status="ready").exists() or not upload or upload.size > MAX_BUNDLE:
                raise ValueError("Choose an initial draft ZIP of up to 6 MB.")
            WebsiteDraftRevision.objects.create(
                project=project, status="ready", bundle=validate_bundle(upload.read()),
                selected_at=timezone.now(), requested_by=request.user,
            )
            messages.success(request, "Private draft imported.")
            return
        try:
            version_id = UUID(request.POST.get("version", ""))
        except ValueError as exc:
            raise ValueError("Choose a valid draft version.") from exc
        version = get_object_or_404(versions, pk=version_id, status="ready")
        if action == "restore":
            version.selected_at = timezone.now()
            version.save(update_fields=["selected_at"])
            messages.success(request, "Draft selected for further review.")
            return
        current = versions.filter(status="ready", selected_at__isnull=False).order_by("-selected_at").first()
        if current != version:
            raise ValueError("The current draft changed. Reload before continuing.")
        if action == "approve":
            if not version.approved_at:
                version.approved_at = timezone.now()
                version.save(update_fields=["approved_at"])
                self.log_change(request, project, f"Approved private website draft {version.pk}.")
            messages.success(request, "Draft approved internally.")
        elif action == "send_to_client":
            if project.payment_status != "paid" or not version.approved_at:
                raise ValueError("Confirm payment and approve the current draft before sending it.")
            if shared_revision_id(project) == version.pk:
                messages.info(request, "This draft is already shared with the client.")
                return
            from .services.website_service import queue_website_notification

            project.preview_url = request.build_absolute_uri(client_preview_path(project.pk, version.pk))
            project.status = "preview"
            project.next_step = "Review the website preview and send feedback or approve the design."
            project.save(update_fields=["preview_url", "status", "next_step", "updated_at"])
            self.log_change(request, project, f"Shared private website draft {version.pk} with the client.")
            queue_website_notification(
                project, "preview_available", "Your website preview is ready",
                "Open your website workspace to review your draft and send feedback.", "customer",
            )
            messages.success(request, "Draft shared in the client workspace.")
        elif action == "revise":
            form = RevisionForm(request.POST)
            if not form.is_valid():
                raise ValueError("Enter revision instructions of up to 8,000 characters.")
            WebsiteDraftRevision.objects.create(
                project=project, status="queued", base=version, prompt=form.cleaned_data["prompt"],
                generate_images=form.cleaned_data.get("generate_images", False),
                requested_by=request.user,
            )
            messages.success(request, "Revision queued for the staging worker.")
        else:
            raise ValueError("Choose a valid draft action.")

    def draft_file(self, request, project_id, revision_id, name):
        project = self.draft_project(request, project_id)
        version = get_object_or_404(project.draft_revisions, pk=revision_id, status="ready")
        prefix = request.build_absolute_uri(reverse(
            "admin:website-draft-file", args=[project_id, revision_id, "site/index.html"]
        )).rsplit("/", 1)[0] + "/"
        return draft_asset_response(version, name, prefix)


def draft_asset_response(version, name, prefix):
    try:
        with ZipFile(BytesIO(version.bundle)) as archive:
            data = archive.read(name)
    except KeyError as exc:
        raise Http404 from exc
    mime = mimetypes.guess_type(name)[0] or "application/octet-stream"
    if name == "review/qa.md":
        mime = "text/plain; charset=utf-8"
    elif name.endswith(".js"):
        mime = "text/javascript"
    response = HttpResponse(data, content_type=mime)
    response["Content-Security-Policy"] = (
        f"sandbox allow-same-origin; default-src 'none'; img-src {prefix} data:; "
        f"style-src {prefix} 'unsafe-inline'; font-src {prefix}; "
        "script-src 'none'; form-action 'none'; base-uri 'none'; frame-ancestors 'self'"
    )
    response["Cache-Control"] = "private, no-store"
    response["Referrer-Policy"] = "no-referrer"
    response["X-Content-Type-Options"] = "nosniff"
    response["X-Frame-Options"] = "SAMEORIGIN"
    return response



def authorized_worker(request):
    token = os.environ.get("WEBSITE_DRAFT_WORKER_TOKEN", "")
    received = request.headers.get("Authorization", "")
    return staging_enabled() and len(token) >= 32 and compare_digest(
        received.encode(), f"Bearer {token}".encode()
    )


@csrf_exempt
@require_POST
def claim(request):
    if not authorized_worker(request):
        raise Http404
    now = timezone.now()
    WebsiteDraftRevision.objects.filter(
        status="running", claimed_at__lt=now - timedelta(minutes=40)
    ).update(status="failed")
    for job in WebsiteDraftRevision.objects.filter(status="queued").defer("bundle").order_by("created_at")[:10]:
        project = job.project
        if not editable(project) or (job.base_id is None and project.payment_status != "paid"):
            WebsiteDraftRevision.objects.filter(pk=job.pk, status="queued").update(status="failed")
            continue
        if WebsiteDraftRevision.objects.filter(pk=job.pk, status="queued").update(
            status="running", claimed_at=now
        ):
            if job.base_id is None:
                return JsonResponse({
                    "id": str(job.pk),
                    "template_id": project.template_id,
                    "brief": {
                        "project_id": project.pk,
                        "workflow_status": project.status,
                        "customer_inputs": {
                            "business_name": project.business_name,
                            "business_type": project.business_type,
                            "description": project.description,
                            "services": project.services,
                            "design_notes": project.design_notes,
                        },
                        "scope": "Build a private informational draft. Leave pickup ordering and delivery out.",
                    },
                })
            return JsonResponse({
                "id": str(job.pk),
                "base": base64.b64encode(job.base.bundle).decode("ascii"),
                "brief": {
                    "project_id": project.pk,
                    "workflow_status": project.status,
                    "customer_inputs": {"business_name": project.business_name},
                    "staff_revision_prompt": job.prompt,
                    "generate_images": job.generate_images,
                },
            })
    return HttpResponse(status=204)


@csrf_exempt
@require_POST
def finish(request, revision_id):
    if not authorized_worker(request):
        raise Http404
    outcome = request.headers.get("X-Draft-Outcome")
    if outcome not in {"ready", "failed"}:
        return HttpResponseBadRequest()
    data = b""
    if outcome == "ready":
        try:
            data = validate_bundle(request.read(MAX_BUNDLE + 1))
        except ValueError:
            return HttpResponseBadRequest()
    updates = {"status": outcome, "bundle": data}
    if outcome == "ready":
        updates["selected_at"] = timezone.now()
    updated = WebsiteDraftRevision.objects.filter(pk=revision_id, status="running").update(**updates)
    if not updated and not WebsiteDraftRevision.objects.filter(pk=revision_id, status=outcome).exists():
        raise Http404
    return HttpResponse(status=204)
