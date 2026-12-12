import hashlib
import hmac
import io
import json
import time
import tempfile
from types import SimpleNamespace
from unittest.mock import patch
from PIL import Image
from pypdf import PdfWriter
from django.contrib.admin import AdminSite
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import OperationalError, transaction
from django.test import RequestFactory, TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from projects.admin_website_service import PROPOSAL_FIELDS, REVISION_REVIEW_EVENT, WebsiteServiceProjectAdmin
from projects.models_website_service import WebsiteServiceEvent, WebsiteServiceMaterial, WebsiteServiceProject
from projects.services.website_service import proposal_fingerprint, queue_website_notification, send_website_notification, sync_checkout_completed, sync_checkout_unavailable


@override_settings(SECURE_SSL_REDIRECT=False)
class WebsiteServiceTests(TestCase):
    def setUp(self):
        self.root = tempfile.TemporaryDirectory()
        self.addCleanup(self.root.cleanup)
        self.storage_settings = override_settings(WEBSITE_MATERIAL_ROOT=self.root.name)
        self.storage_settings.enable()
        self.addCleanup(self.storage_settings.disable)
        # FileField storage is initialized with the model; swap its location for this test only.
        self.field = WebsiteServiceMaterial._meta.get_field("file")
        self.old_storage = self.field.storage
        from projects.models_website_service import website_material_storage
        self.field.storage = website_material_storage()
        self.addCleanup(setattr, self.field, "storage", self.old_storage)
        self.owner = get_user_model().objects.create_user(email="website-owner@example.test", password="test-only-password")
        self.other = get_user_model().objects.create_user(email="website-other@example.test", password="test-only-password")
        self.client = APIClient()
        self.client.force_authenticate(self.owner)
        self.base = "/api/projects/website-service-projects/"

    def create(self, **extra):
        payload = {"business_name": "Example Kitchen", "business_type": "restaurant",
                   "template_id": "restaurant-food", "business_locations": "San Antonio, TX"}
        payload.update(extra)
        response = self.client.post(self.base, payload, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        return response.data

    @override_settings(WEBSITE_QUOTE_CART_ENABLED=True, DEPLOYMENT_ENVIRONMENT="staging")
    @patch("projects.views.website_service.queue_website_notification")
    @patch("projects.views.website_service.queue_website_request_owner_sms")
    def test_business_locations_are_required_only_on_submission_and_visible_to_staff(self, sms, email):
        admin = WebsiteServiceProjectAdmin(WebsiteServiceProject, AdminSite())
        request = RequestFactory().get("/")
        request.user = self.owner
        for path, selections, subtotal in [
            ("build", ["multi-page", "menu-entry", "action-tracking", "care"], 115000),
            ("improve", ["hosted-checkout", "care"], 25000),
        ]:
            for answer in ("San Antonio, TX", "Tulsa, OK", "San Antonio, TX\nTulsa, OK", "Not sure yet"):
                with self.subTest(path=path, answer=answer):
                    draft = self.create(
                        quote_path=path, quote_items=selections, business_locations="",
                        current_website="https://example.test/" if path == "improve" else "",
                        description="Build or improve our site.", contact_details="Contact on file.",
                    )
                    url = f'{self.base}{draft["id"]}/'
                    rejected = self.client.post(url + "submit/")
                    self.assertEqual(rejected.status_code, 400)
                    self.assertIn("business locations", rejected.data["detail"])
                    self.assertEqual(self.client.get(url).data["status"], "brief")
                    saved = self.client.patch(url, {"business_locations": answer}, format="json")
                    self.assertEqual(saved.status_code, 200, saved.data)
                    reopened = self.client.get(url).data
                    self.assertEqual(reopened["business_locations"], answer)
                    self.assertEqual(reopened["quote_snapshot"], draft["quote_snapshot"])
                    self.assertEqual(reopened["quote_snapshot"]["one_time_cents"], subtotal)
                    self.assertEqual(reopened["quote_snapshot"]["monthly_cents"], 4900)

                    submitted = self.client.post(url + "submit/")
                    self.assertEqual(submitted.status_code, 200, submitted.data)
                    self.assertEqual(submitted.data["status"], "review")
                    self.assertEqual(submitted.data["quote_snapshot"], draft["quote_snapshot"])
                    project = WebsiteServiceProject.objects.get(pk=draft["id"])
                    staff_answer = admin.business_locations_review(project)
                    self.assertIn(answer, staff_answer)
                    self.assertEqual("Staff follow-up needed" in staff_answer, answer == "Not sure yet")
                    fields = admin.get_fields(request, project)
                    self.assertLess(fields.index("business_locations_review"), fields.index("proposal_deliverables"))

    def test_existing_submitted_request_with_no_business_locations_stays_valid(self):
        draft = self.create(business_locations="")
        WebsiteServiceProject.objects.filter(pk=draft["id"]).update(status="review")
        url = f'{self.base}{draft["id"]}/'
        response = self.client.post(url + "submit/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "review")
        self.assertEqual(response.data["business_locations"], "")

    def prepare_checkout(self, project, session_id="cs_test_expected", price_cents=150000):
        project.proposal_deliverables = "Five-page responsive website and content setup"
        project.service_terms = "One build, two revision rounds, customer owns the delivered files."
        project.refund_terms = "Refundable before work begins; completed work is non-refundable."
        project.quoted_price_cents = price_cents
        project.proposal_sent_at = timezone.now()
        project.payment_status = "checkout"
        project.stripe_checkout_session_id = session_id
        project.save()
        project.checkout_proposal_fingerprint = proposal_fingerprint(project)
        project.save(update_fields=["checkout_proposal_fingerprint"])
        return {
            "id": session_id,
            "payment_status": "paid",
            "payment_intent": "pi_test_paid",
            "amount_total": price_cents,
            "currency": "usd",
            "metadata": {
                "kind": "website_service",
                "website_service_project_id": str(project.pk),
                "proposal_fingerprint": project.checkout_proposal_fingerprint,
            },
        }

    @override_settings(WEBSITE_QUOTE_CART_ENABLED=True, POSTMARK_SERVER_TOKEN="")
    def test_fictional_quote_flows_from_brief_to_staff_proposal(self):
        anonymous = APIClient()
        catalog = anonymous.get(self.base + "quote_catalog/")
        self.assertTrue(catalog.data["enabled"])
        self.assertEqual(anonymous.post(self.base, {"business_name": "Fictional Cedar Kitchen"}).status_code, 401)
        record = self.create(
            business_name="Fictional Cedar Kitchen", description="A fictional menu and website.",
            contact_details="hello@example.test",
            quote_items=["multi-page", "menu-entry", "action-tracking", "analytics", "static-menu", "ordering-link", "care", "custom-ordering"],
            quote_snapshot={"one_time_cents": 1}, quoted_price_cents=1,
        )
        saved = record["quote_snapshot"]
        self.assertEqual((saved["one_time_cents"], saved["monthly_cents"]), (115000, 4900))
        self.assertTrue(saved["custom_quote"])
        self.assertIsNone(record["quoted_price_cents"])
        url = f'{self.base}{record["id"]}/'
        with patch("projects.views.website_service.queue_website_notification") as notify:
            self.assertEqual(self.client.post(url + "submit/").status_code, 200)
            self.assertEqual(self.client.post(url + "submit/").status_code, 200)
        self.assertEqual([call.args[1] for call in notify.call_args_list],
                         ["project_submitted", "submission_confirmed"])
        self.assertEqual(self.client.patch(url, {"quote_items": []}, format="json").status_code, 400)
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.force_authenticate(self.owner)
        project = WebsiteServiceProject.objects.get(pk=record["id"])
        request = RequestFactory().get("/admin/", {"quote_preview": "1"})
        request.user = get_user_model().objects.create_superuser(
            email="fictional-staff@example.test", password="test-only-password",
        )
        model_admin = WebsiteServiceProjectAdmin(WebsiteServiceProject, AdminSite())
        form = model_admin.get_form(request, project, change=True)(instance=project)
        scope = form.initial["proposal_deliverables"]
        self.assertIn("Menu data entry", scope)
        self.assertIn("Requested custom work: A fictional menu and website.", scope)
        self.assertNotIn("$", scope)
        self.assertNotIn("estimate", scope.lower())
        self.assertIsNone(form.initial["quoted_price_cents"])
        project.refresh_from_db()
        self.assertFalse(project.proposal_deliverables)
        self.revise_in_admin(project, proposal_deliverables=scope, quoted_price_cents=110000,
                             service_terms="Fictional scope.", refund_terms="Fictional terms.")
        visible = self.client.get(url).data
        self.assertEqual(visible["quoted_price_cents"], 110000)
        self.assertEqual(visible["quote_snapshot"], saved)

    @override_settings(WEBSITE_QUOTE_CART_ENABLED=True)
    def test_duplicate_or_incompatible_items_are_rejected(self):
        for items in (["multi-page", "multi-page"], ["one-page", "multi-page"], ["unknown"]):
            with self.subTest(items=items):
                response = self.client.post(self.base, {
                    "business_name": "Fictional Cedar Kitchen", "business_type": "restaurant", "quote_items": items,
                }, format="json")
                self.assertEqual(response.status_code, 400)

    @override_settings(WEBSITE_QUOTE_CART_ENABLED=True, DEPLOYMENT_ENVIRONMENT="staging")
    def test_menu_editor_is_hidden_from_guests_and_existing_snapshot_is_preserved(self):
        items = APIClient().get(self.base + "quote_catalog/").data["items"]
        offered = {item["id"]: item for item in items}
        self.assertNotIn("menu-editor", offered)
        self.assertNotIn("self-service", offered["multi-page"]["scope"].lower())
        self.assertEqual(offered["static-menu"]["one_time_cents"], 12500)
        self.assertEqual(offered["menu-entry"]["one_time_cents"], 12000)

        record = self.create(quote_items=["static-menu", "menu-entry"])
        self.assertEqual(record["quote_snapshot"]["one_time_cents"], 24500)
        url = f'{self.base}{record["id"]}/'
        payload = {"business_name": "Fictional Cedar Kitchen", "business_type": "restaurant",
                   "quote_items": ["menu-editor"]}
        self.assertEqual(self.client.post(self.base, payload, format="json").status_code, 400)
        self.assertEqual(self.client.patch(url, {"quote_items": ["menu-editor"]}, format="json").status_code, 400)
        self.assertEqual(self.client.get(url).data["quote_snapshot"], record["quote_snapshot"])

        legacy = {
            "catalog_version": "sample-v1",
            "items": [{"id": "menu-editor", "name": "Standalone restaurant menu setup",
                       "scope": "Customer menu editing.", "one_time_cents": 25000, "monthly_cents": 0}],
            "one_time_cents": 25000, "monthly_cents": 0, "custom_quote": False,
        }
        WebsiteServiceProject.objects.filter(pk=record["id"]).update(quote_snapshot=legacy)
        response = self.client.patch(url, {"description": "Updated fictional brief."}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["quote_snapshot"], legacy)

    @override_settings(WEBSITE_QUOTE_CART_ENABLED=True)
    def test_standalone_from_quote_and_optional_subscription(self):
        record = self.create(quote_path="improve", current_website="https://example.test/",
                             quote_items=["hosted-checkout", "custom-ordering"])
        quote = record["quote_snapshot"]
        self.assertEqual((quote["path"], quote["one_time_cents"], quote["monthly_cents"]), ("improve", 25000, 0))
        self.assertTrue(quote["starting_price"])
        from projects.services.website_quote import quote_estimate
        custom = self.create(quote_items=["custom-ordering"])["quote_snapshot"]
        self.assertEqual(quote_estimate(custom), "Custom scope requires a separate quote.")
        self.assertTrue(quote["custom_quote"])
        self.assertIsNone(next(item for item in quote["items"] if item["id"] == "custom-ordering")["one_time_cents"])
        for configured, expected in [(False, 17500), (True, 8000)]:
            tracking = self.create(existing_analytics=configured, quote_items=["action-tracking", "care"])
            self.assertEqual((tracking["quote_snapshot"]["one_time_cents"], tracking["quote_snapshot"]["monthly_cents"]),
                             (expected, 4900))

    @override_settings(WEBSITE_QUOTE_CART_ENABLED=True, DEPLOYMENT_ENVIRONMENT="staging")
    def test_staging_menu_editor_is_a_standalone_existing_restaurant_service(self):
        self.assertNotIn("menu-editor", {item["id"] for item in APIClient().get(self.base + "quote_catalog/").data["items"]})
        items = self.client.get(self.base + "quote_catalog/").data["items"]
        editor = next(item for item in items if item["id"] == "menu-editor")
        self.assertEqual(editor["one_time_cents"], 25000)
        self.assertTrue(editor["existing_only"])
        self.assertFalse(editor["included_with_standard"])

        self.assertEqual(self.create(quote_items=["multi-page"])["quote_snapshot"]["one_time_cents"], 95000)
        record = self.create(quote_path="improve", current_website="https://example.test",
                             quote_items=["menu-editor"])
        self.assertEqual(record["quote_snapshot"]["one_time_cents"], 25000)
        for business, path in [("restaurant", "build"), ("contractor", "improve")]:
            response = self.client.post(self.base, {
                "business_name": "Fictional Website", "business_type": business,
                "quote_path": path, "quote_items": ["menu-editor"],
            }, format="json")
            self.assertEqual(response.status_code, 400)

    @override_settings(WEBSITE_QUOTE_CART_ENABLED=False)
    def test_catalog_and_selection_are_disabled_by_default(self):
        self.assertEqual(APIClient().get(self.base + "quote_catalog/").data, {"enabled": False, "items": []})
        response = self.client.post(self.base, {"business_name": "Fictional", "quote_items": ["one-page"]}, format="json")
        self.assertEqual(response.status_code, 400)

    @override_settings(
        DEPLOYMENT_ENVIRONMENT="staging", WEBSITE_REQUEST_STAFF_EMAIL="website-staff@example.test",
        WEBSITE_REQUEST_OWNER_SMS_ENABLED=True, WEBSITE_REQUEST_OWNER_SMS_TO="+12025550123",
    )
    @patch("projects.services.website_service.send_compliant_sms")
    @patch("projects.services.website_service.send_postmark_email")
    def test_submit_dispatches_independent_staff_email_and_sms_once(self, email, sms):
        for broken in ("none", "email", "sms"):
            with self.subTest(broken=broken):
                def email_result(**kwargs):
                    if broken == "email" and kwargs["to_email"] == "website-staff@example.test":
                        raise RuntimeError("Email unavailable")
                    return True, "Accepted"

                email.reset_mock()
                email.side_effect = email_result
                sms.reset_mock()
                sms.return_value = {"ok": True}
                sms.side_effect = RuntimeError("SMS unavailable") if broken == "sms" else None
                with self.captureOnCommitCallbacks(execute=True):
                    brief = self.create(description="Fictional brief.", contact_details="Email on file.")
                email.assert_not_called()
                sms.assert_not_called()

                with self.captureOnCommitCallbacks(execute=True):
                    for _ in range(2):
                        response = self.client.post(f'{self.base}{brief["id"]}/submit/')
                        self.assertEqual(response.status_code, 200)
                        self.assertEqual(response.data["status"], "review")
                    email.assert_not_called()
                    sms.assert_not_called()
                self.assertEqual(
                    [(call.kwargs["to_email"], call.kwargs["subject"]) for call in email.call_args_list],
                    [("website-staff@example.test", "New website project submitted"),
                     (self.owner.email, "We received your website brief")],
                )
                sms.assert_called_once_with(
                    "+12025550123", f'MyHomeBro: Website request #{brief["id"]} is ready for review.',
                    category="website_request_staff", dedupe_key=f'website_request_staff:{brief["id"]}',
                )
                self.assertEqual(dict(WebsiteServiceEvent.objects.filter(project_id=brief["id"])
                                      .values_list("event_type", "delivered")), {
                    "project_submitted": broken != "email", "project_submitted_sms": broken != "sms",
                    "submission_confirmed": True,
                })

    @override_settings(
        DEPLOYMENT_ENVIRONMENT="production", WEBSITE_REQUEST_OWNER_SMS_ENABLED=True,
        WEBSITE_REQUEST_OWNER_SMS_PRODUCTION_ENABLED=False, WEBSITE_REQUEST_STAFF_EMAIL="staff@example.test",
    )
    @patch("projects.services.website_service.send_compliant_sms")
    @patch("projects.services.website_service.send_postmark_email", return_value=(True, "Accepted"))
    def test_website_request_sms_is_off_in_production(self, email, sms):
        brief = self.create(description="Fictional brief.", contact_details="Email on file.")
        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(self.client.post(f'{self.base}{brief["id"]}/submit/').status_code, 200)
        sms.assert_not_called()
        self.assertEqual(email.call_args_list[0].kwargs["to_email"], "staff@example.test")
        self.assertEqual(email.call_count, 2)

    @override_settings(
        DEPLOYMENT_ENVIRONMENT="production", WEBSITE_REQUEST_OWNER_SMS_ENABLED=False,
        WEBSITE_REQUEST_OWNER_SMS_PRODUCTION_ENABLED=True, WEBSITE_REQUEST_OWNER_SMS_TO="+12025550123",
        WEBSITE_REQUEST_STAFF_EMAIL="staff@example.test",
    )
    @patch("projects.services.website_service.send_compliant_sms", return_value={"ok": True})
    @patch("projects.services.website_service.send_postmark_email", return_value=(True, "Accepted"))
    def test_production_sms_uses_only_its_production_switch_and_deduplicates(self, email, sms):
        brief = self.create(description="Fictional brief.", contact_details="Email on file.")
        with self.captureOnCommitCallbacks(execute=True):
            for _ in range(2):
                self.assertEqual(self.client.post(f'{self.base}{brief["id"]}/submit/').status_code, 200)
        sms.assert_called_once()
        self.assertEqual(email.call_count, 2)
        event = WebsiteServiceEvent.objects.get(project_id=brief["id"], event_type="project_submitted_sms")
        self.assertEqual((event.recipient, event.detail), ("", "provider_accepted"))

    @override_settings(DEPLOYMENT_ENVIRONMENT="production", WEBSITE_QUOTE_CART_ENABLED=True)
    def test_production_catalog_has_its_own_switch_and_rejects_the_staging_editor(self):
        with self.settings(WEBSITE_QUOTE_CART_PRODUCTION_ENABLED=False):
            self.assertEqual(self.client.get(self.base + "quote_catalog/").data, {"enabled": False, "items": []})
        with self.settings(WEBSITE_QUOTE_CART_PRODUCTION_ENABLED=True):
            catalog_response = self.client.get(self.base + "quote_catalog/").data
            self.assertTrue(catalog_response["enabled"])
            self.assertNotIn("menu-editor", {item["id"] for item in catalog_response["items"]})
            self.assertEqual(self.create(quote_items=["multi-page"])["quote_snapshot"]["one_time_cents"], 95000)
            response = self.client.post(self.base, {
                "business_name": "Fictional Cafe", "business_type": "restaurant",
                "quote_path": "improve", "quote_items": ["menu-editor"],
            }, format="json")
            self.assertEqual(response.status_code, 400)

    @override_settings(DEPLOYMENT_ENVIRONMENT="production", STRIPE_ENABLED=True,
                       FRONTEND_URL="https://app.example.test")
    @patch("stripe.checkout.Session.create")
    def test_production_checkout_requires_live_key_and_website_switch(self, create_session):
        project = WebsiteServiceProject.objects.get(pk=self.create()["id"])
        self.prepare_checkout(project)
        from projects.services.website_proposal_pricing import confirmed_proposal_prices

        project.proposal_pricing = confirmed_proposal_prices({
            "items": [{"name": "Website", "amount_cents": 150000, "tax_cents": 0}],
            "tax_note": "Fictional tax determination",
            "tax_rate_bps": 0,
            "taxable_base_cents": 0,
        })
        project.stripe_checkout_session_id = None
        project.save(update_fields=["stripe_checkout_session_id", "proposal_pricing"])
        url = f"{self.base}{project.pk}/"
        payload = {"accept_terms": True, "proposal_fingerprint": proposal_fingerprint(project)}
        for enabled, key in ((False, "sk_live_fixture"), (True, "sk_test_fixture"), (True, "")):
            with self.settings(WEBSITE_SERVICE_STRIPE_LIVE_ENABLED=enabled, STRIPE_SECRET_KEY=key):
                self.assertFalse(self.client.get(url).data["checkout_eligible"])
                response = self.client.post(url + "checkout/", payload, format="json")
                self.assertEqual(response.status_code, 400)
                self.assertIn("Website checkout is unavailable", str(response.data))
        create_session.assert_not_called()

        create_session.return_value = SimpleNamespace(id="cs_live_fixture", url="https://checkout.stripe.test/session")
        with self.settings(WEBSITE_SERVICE_STRIPE_LIVE_ENABLED=True, STRIPE_SECRET_KEY="sk_live_fixture"):
            self.assertTrue(self.client.get(url).data["checkout_eligible"])
            response = self.client.post(url + "checkout/", payload, format="json")
            self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(create_session.call_args.kwargs["api_key"], "sk_live_fixture")
        self.assertEqual(create_session.call_args.kwargs["mode"], "payment")

    @override_settings(
        DEPLOYMENT_ENVIRONMENT="production",
        FRONTEND_URL="https://website.example.test",
        WEBSITE_REQUEST_STAFF_EMAIL="staff@example.test",
        WEBSITE_REQUEST_OWNER_SMS_PRODUCTION_ENABLED=False,
    )
    @patch("projects.services.website_service.send_postmark_email", return_value=(True, "Captured"))
    def test_quote_first_emails_and_customer_question_route(self, send_email):
        brief = self.create(description="Fictional brief.", contact_details="Email on file.")
        project_id = brief["id"]
        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(self.client.post(f"{self.base}{project_id}/submit/").status_code, 200)
        confirmation = next(call.kwargs for call in send_email.call_args_list
                            if call.kwargs["subject"] == "We received your website brief")
        self.assertIn("dashboard", confirmation["text_body"])
        self.assertIn("Send us a message", confirmation["text_body"])
        self.assertNotIn("checkout", confirmation["text_body"].lower())
        with self.captureOnCommitCallbacks(execute=True):
            self.revise_in_admin(
                WebsiteServiceProject.objects.get(pk=project_id),
                quoted_price_cents=115000, proposal_deliverables="Fictional scope",
                service_terms="Fictional terms", refund_terms="Fictional refund terms",
            )
        proposal = next(call.kwargs for call in send_email.call_args_list
                        if call.kwargs["subject"] == "Your website proposal is ready")
        self.assertIn("send us a message", proposal["text_body"])
        self.assertNotIn("paying", proposal["text_body"])
        detail = self.client.get(f"{self.base}{project_id}/").data
        self.assertFalse(detail["checkout_eligible"])
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(f"{self.base}{project_id}/requests/",
                                        {"message": "Can we discuss the scope?"}, format="json")
        self.assertEqual(response.status_code, 201)
        project = WebsiteServiceProject.objects.get(pk=project_id)
        self.assertTrue(project.requests.filter(message="Can we discuss the scope?").exists())
        message = send_email.call_args.kwargs
        self.assertEqual(message["to_email"], "staff@example.test")
        self.assertEqual(message["subject"], "Website customer request received")
        self.assertIn(f"/admin/projects/websiteserviceproject/{project_id}/change/", message["text_body"])

    def revise_in_admin(self, project, **proposal):
        model_admin = WebsiteServiceProjectAdmin(WebsiteServiceProject, AdminSite())
        for field, value in proposal.items():
            setattr(project, field, value)
        with patch.object(model_admin, "message_user"):
            model_admin.save_model(
                RequestFactory().post("/admin/"), project,
                SimpleNamespace(changed_data=list(proposal)), change=True,
            )

    @override_settings(POSTMARK_SERVER_TOKEN="", SUPPORT_EMAIL="")
    def test_paid_proposal_is_readonly_and_stale_staff_save_preserves_payment(self):
        project = WebsiteServiceProject.objects.get(pk=self.create()["id"])
        session = self.prepare_checkout(project)
        accepted = {field: getattr(project, field) for field in PROPOSAL_FIELDS}
        self.assertTrue(sync_checkout_completed(session))
        paid = WebsiteServiceProject.objects.get(pk=project.pk)
        model_admin = WebsiteServiceProjectAdmin(WebsiteServiceProject, AdminSite())
        request = RequestFactory().get("/admin/")
        self.assertTrue(set(PROPOSAL_FIELDS).issubset(model_admin.get_readonly_fields(request, paid)))

        self.revise_in_admin(
            project, quoted_price_cents=100, proposal_deliverables="Different scope",
            service_terms="Different service terms", refund_terms="Different refund terms",
        )
        project.refresh_from_db()
        self.assertEqual({field: getattr(project, field) for field in PROPOSAL_FIELDS}, accepted)
        self.assertEqual(project.proposal_sent_at, paid.proposal_sent_at)
        self.assertEqual(project.payment_status, "paid")
        self.assertEqual(project.paid_at, paid.paid_at)
        self.assertEqual(project.stripe_payment_intent_id, session["payment_intent"])
        self.assertEqual(project.events.filter(event_type=REVISION_REVIEW_EVENT).count(), 1)

    @override_settings(STRIPE_SECRET_KEY="rk_test_website", WEBSITE_SERVICE_STRIPE_LIVE_ENABLED=False)
    @patch("stripe.checkout.Session.expire")
    def test_unpaid_revision_expires_old_checkout_before_replacing_proposal(self, expire):
        project = WebsiteServiceProject.objects.get(pk=self.create()["id"])
        old_session = self.prepare_checkout(project)
        project.terms_accepted_at = timezone.now()
        project.save(update_fields=["terms_accepted_at"])
        expire.return_value = SimpleNamespace(id=old_session["id"], status="expired", payment_status="unpaid")

        self.revise_in_admin(project, quoted_price_cents=200000)

        expire.assert_called_once_with(old_session["id"], api_key="rk_test_website")
        project.refresh_from_db()
        self.assertEqual(project.quoted_price_cents, 200000)
        self.assertEqual(project.payment_status, "checkout")
        self.assertIsNone(project.stripe_checkout_session_id)
        self.assertIsNone(project.terms_accepted_at)
        self.assertFalse(sync_checkout_completed(old_session))

    @override_settings(
        STRIPE_SECRET_KEY="rk_test_website", WEBSITE_SERVICE_STRIPE_LIVE_ENABLED=False,
        SUPPORT_EMAIL="support@example.test",
    )
    @patch("stripe.checkout.Session.retrieve")
    @patch("stripe.checkout.Session.expire")
    @patch("projects.services.website_service.send_postmark_email", return_value=(True, ""))
    def test_payment_during_revision_keeps_original_proposal_and_flags_review(self, send_email, expire, retrieve):
        from stripe import InvalidRequestError

        project = WebsiteServiceProject.objects.get(pk=self.create()["id"])
        session = self.prepare_checkout(project)
        expire.side_effect = InvalidRequestError("Session is complete", param=None)
        retrieve.return_value = SimpleNamespace(id=session["id"], status="complete", payment_status="paid")

        self.revise_in_admin(project, quoted_price_cents=200000)
        self.revise_in_admin(project, quoted_price_cents=200000)
        project.refresh_from_db()
        self.assertEqual(project.quoted_price_cents, session["amount_total"])
        self.assertEqual(project.stripe_checkout_session_id, session["id"])
        self.assertEqual(project.events.filter(event_type=REVISION_REVIEW_EVENT).count(), 1)

        with self.captureOnCommitCallbacks(execute=True):
            self.assertTrue(sync_checkout_completed(session))
        with self.captureOnCommitCallbacks(execute=True):
            self.assertTrue(sync_checkout_completed(session))
        project.refresh_from_db()
        self.assertEqual(project.payment_status, "paid")
        self.assertEqual(project.stripe_payment_intent_id, session["payment_intent"])
        self.assertEqual(send_email.call_count, 2)

    def test_login_required(self):
        self.client.force_authenticate(None)
        self.assertIn(self.client.get(self.base).status_code, [401, 403])
        self.assertIn(self.client.post(self.base, {"business_name": "No"}, format="json").status_code, [401, 403])

    def test_project_persists_for_current_user_and_ignores_staff_fields(self):
        project = self.create(owner=self.other.pk, status="launched", preview_url="https://example.test/")
        row = WebsiteServiceProject.objects.get(pk=project["id"])
        self.assertEqual(row.owner, self.owner)
        self.assertEqual(row.status, "brief")
        self.assertEqual(row.preview_url, "")
        response = self.client.patch(f'{self.base}{row.pk}/', {"description": "Menu and catering", "status": "launched"}, format="json")
        self.assertEqual(response.status_code, 200)
        row.refresh_from_db()
        self.assertEqual(row.description, "Menu and catering")
        self.assertEqual(row.status, "brief")

    def test_other_account_cannot_list_edit_submit_upload_or_request(self):
        project = self.create()
        self.client.force_authenticate(self.other)
        response = self.client.get(self.base)
        rows = response.data if isinstance(response.data, list) else response.data["results"]
        self.assertEqual(rows, [])
        url = f'{self.base}{project["id"]}/'
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.patch(url, {"business_name": "Stolen"}, format="json").status_code, 404)
        for action in ["submit", "materials", "requests"]:
            self.assertEqual(self.client.post(url + action + "/", {}, format="json").status_code, 404)

    def test_submit_requires_complete_brief_and_is_repeatable(self):
        project = self.create()
        url = f'{self.base}{project["id"]}/'
        self.assertEqual(self.client.post(url + "submit/").status_code, 400)
        self.client.patch(url, {"description": "Show our menu", "contact_details": "Example phone and hours"}, format="json")
        self.assertEqual(self.client.post(url + "submit/").data["status"], "review")
        self.assertEqual(self.client.post(url + "submit/").data["status"], "review")
        self.assertEqual(WebsiteServiceProject.objects.count(), 1)

    def test_private_material_download_and_file_validation(self):
        project = self.create()
        url = f'{self.base}{project["id"]}/'
        buffer = io.BytesIO()
        Image.new("RGB", (2, 2), "green").save(buffer, format="PNG")
        content = buffer.getvalue()
        upload = SimpleUploadedFile("logo.png", content, content_type="image/png")
        response = self.client.post(url + "materials/", {"file": upload}, format="multipart")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertNotIn("file", response.data)
        file_url = url + f'materials/{response.data["id"]}/download/'
        response = self.client.get(file_url)
        self.assertEqual(response.status_code, 200)
        self.assertIn("attachment", response["Content-Disposition"])
        self.assertEqual(b"".join(response.streaming_content), content)
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get(file_url).status_code, 404)
        self.client.force_authenticate(self.owner)
        for name, data in [("bad.png", b"not an image"), ("bad.html", b"<script>"), ("bad.pdf", b"not a pdf"), ("big.pdf", b"%PDF-" + b"x" * (5 * 1024 * 1024))]:
            response = self.client.post(url + "materials/", {"file": SimpleUploadedFile(name, data)}, format="multipart")
            self.assertEqual(response.status_code, 400)
        self.assertEqual(WebsiteServiceMaterial.objects.count(), 1)

    def test_structurally_valid_pdf_is_accepted_and_fake_pdf_is_rejected(self):
        project = self.create()
        url = f'{self.base}{project["id"]}/materials/'
        pdf = io.BytesIO()
        writer = PdfWriter()
        writer.add_blank_page(width=72, height=72)
        writer.write(pdf)
        response = self.client.post(url, {"file": SimpleUploadedFile("brief.pdf", pdf.getvalue(), content_type="application/pdf")}, format="multipart")
        self.assertEqual(response.status_code, 201, response.data)
        response = self.client.post(url, {"file": SimpleUploadedFile("fake.pdf", b"%PDF-not-a-document", content_type="application/pdf")}, format="multipart")
        self.assertEqual(response.status_code, 400)

    def test_request_and_staff_response_are_visible_to_owner(self):
        project = self.create()
        url = f'{self.base}{project["id"]}/'
        response = self.client.post(url + "requests/", {"message": "Please add a catering page", "status": "done", "response": "forged"}, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["status"], "open")
        self.assertEqual(response.data["response"], "")
        row = WebsiteServiceProject.objects.get(pk=project["id"]).requests.get()
        row.response = "Added to the next preview"
        row.status = "done"
        row.save()
        self.assertEqual(self.client.get(url).data["requests"][0]["response"], row.response)

    def test_invalid_template_rejected(self):
        response = self.client.post(self.base, {"business_name": "Example", "template_id": "../../etc/passwd"}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_customer_cannot_forge_proposal_or_payment_fields(self):
        project = self.create(
            quoted_price_cents=1,
            proposal_deliverables="Forged",
            refund_terms="Forged",
            payment_status="paid",
        )
        row = WebsiteServiceProject.objects.get(pk=project["id"])
        self.assertIsNone(row.quoted_price_cents)
        self.assertEqual(row.proposal_deliverables, "")
        self.assertEqual(row.payment_status, "not_ready")

    @override_settings(WEBSITE_QUOTE_CART_ENABLED=True, DEPLOYMENT_ENVIRONMENT="staging",
                       STRIPE_SECRET_KEY="sk_test_website", FRONTEND_URL="https://app.example.test")
    @patch("stripe.checkout.Session.create")
    def test_itemized_checkout_and_receipt_match_staff_confirmed_total(self, create_session):
        from projects.services.website_proposal_pricing import confirmed_proposal_prices, proposal_prices_from_cart

        for index, (menu_price, tax, base, rate, total, label) in enumerate([
            (12000, 0, 0, 0, 115000, "Sales tax (0% on $0.00)"),
            (11000, 7508, 91000, 825, 121508, "Sales tax (8.25% on $910.00)"),
            (12000, 7590, 92000, 825, 122590, "Sales tax (8.25% on $920.00)"),
        ]):
            with self.subTest(tax=tax):
                draft = self.create(quote_items=["multi-page", "menu-entry", "action-tracking", "care"])
                project = WebsiteServiceProject.objects.get(pk=draft["id"])
                self.assertEqual(project.quote_snapshot["one_time_cents"], 115000)
                pricing = proposal_prices_from_cart(project.quote_snapshot)
                menu = next(item for item in pricing["items"] if item["name"] == "Menu data entry")
                menu["amount_cents"] = menu_price
                pricing["items"][0]["tax_cents"] = tax
                pricing.update(tax_note="Fictional tax determination", tax_rate_bps=rate, taxable_base_cents=base)
                if tax:
                    with self.assertRaisesRegex(ValueError, "must add up"):
                        confirmed_proposal_prices({**pricing, "taxable_base_cents": 0})
                pricing = confirmed_proposal_prices(pricing)
                with patch("projects.admin_website_service.queue_website_notification"):
                    self.revise_in_admin(
                        project, proposal_pricing=pricing, proposal_deliverables="Approved fictional scope",
                        service_terms="Fictional service terms", refund_terms="Fictional refund terms",
                    )
                project.refresh_from_db()
                self.assertEqual(project.quoted_price_cents, total)
                self.assertEqual(pricing["monthly"][0]["amount_cents"], 4900)
                create_session.return_value = SimpleNamespace(id=f"cs_test_itemized_{index}", url="https://checkout.stripe.test/session")
                response = self.client.post(f"{self.base}{project.pk}/checkout/", {
                    "accept_terms": True, "proposal_fingerprint": proposal_fingerprint(project),
                }, format="json")
                self.assertEqual(response.status_code, 200, response.data)
                request = create_session.call_args.kwargs
                self.assertEqual(request["mode"], "payment")
                self.assertEqual([line["price_data"]["unit_amount"] for line in request["line_items"]],
                                 [95000, menu_price, 8000] + ([tax] if tax else []))
                if tax:
                    self.assertEqual(request["line_items"][-1]["price_data"]["product_data"]["name"], label)
                project.refresh_from_db()
                self.assertEqual(project.accepted_pricing, pricing)
                event = dict(id=create_session.return_value.id, metadata=request["metadata"],
                             amount_total=total, payment_status="paid", currency="usd",
                             payment_intent=f"pi_test_itemized_{index}")
                self.assertFalse(sync_checkout_completed({**event, "amount_total": total + 1}))
                with patch("projects.services.website_service.queue_website_notification") as notify:
                    self.assertTrue(sync_checkout_completed(event))
                    project.refresh_from_db()
                    first_paid_at = project.paid_at
                    self.assertTrue(sync_checkout_completed(event))
                    self.assertEqual(notify.call_count, 2)
                    receipt = notify.call_args_list[0].args[3]
                    self.assertIn(f"Total paid: ${total / 100:,.2f}", receipt)
                    self.assertIn(f"{label}: ${tax / 100:,.2f}", receipt)
                project.refresh_from_db()
                self.assertEqual(project.paid_at, first_paid_at)
                self.assertEqual(project.paid_amount_cents, total)
                self.assertEqual(project.payment_status, "paid")

    @override_settings(STRIPE_SECRET_KEY="sk_test_website", FRONTEND_URL="https://app.example.test")
    @patch("stripe.checkout.Session.create")
    def test_checkout_requires_complete_terms_and_is_separate_from_project_payments(self, create_session):
        project_data = self.create()
        project = WebsiteServiceProject.objects.get(pk=project_data["id"])
        project.proposal_deliverables = "Five-page responsive website and content setup"
        project.service_terms = "One build, two revision rounds, customer owns the delivered files."
        project.refund_terms = "Refundable before work begins; completed work is non-refundable."
        project.quoted_price_cents = 150000
        project.proposal_sent_at = timezone.now()
        project.payment_status = "checkout"
        project.save()
        url = f"{self.base}{project.pk}/checkout/"
        self.assertEqual(self.client.post(url, {"accept_terms": False}, format="json").status_code, 400)
        create_session.return_value = SimpleNamespace(id="cs_test_website", url="https://checkout.stripe.test/session")
        response = self.client.post(url, {"accept_terms": True, "proposal_fingerprint": proposal_fingerprint(project)}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["checkout_url"], create_session.return_value.url)
        kwargs = create_session.call_args.kwargs
        self.assertEqual(kwargs["metadata"]["kind"], "website_service")
        self.assertEqual(kwargs["line_items"][0]["price_data"]["unit_amount"], 150000)
        self.assertEqual(kwargs["line_items"][0]["price_data"]["currency"], "usd")
        self.assertEqual(kwargs["metadata"]["proposal_fingerprint"], kwargs["payment_intent_data"]["metadata"]["proposal_fingerprint"])
        project.refresh_from_db()
        self.assertEqual(project.stripe_checkout_session_id, "cs_test_website")
        self.assertEqual(project.checkout_proposal_fingerprint, kwargs["metadata"]["proposal_fingerprint"])
        self.assertIsNotNone(project.terms_accepted_at)

    @override_settings(STRIPE_SECRET_KEY="sk_test_website", WEBSITE_SERVICE_STRIPE_LIVE_ENABLED=False)
    @patch("stripe.checkout.Session.create")
    @patch("stripe.checkout.Session.retrieve")
    def test_checkout_requires_fresh_acceptance_after_same_price_revision(self, retrieve_session, create_session):
        project = WebsiteServiceProject.objects.get(pk=self.create()["id"])
        self.prepare_checkout(project, session_id=None)
        url = f"{self.base}{project.pk}/"
        displayed = self.client.get(url).data

        self.revise_in_admin(project, service_terms="Updated service terms with the same price")
        revised = self.client.get(url).data
        self.assertEqual(displayed["quoted_price_cents"], revised["quoted_price_cents"])
        self.assertNotEqual(displayed["proposal_fingerprint"], revised["proposal_fingerprint"])

        missing = self.client.post(f"{url}checkout/", {"accept_terms": True}, format="json")
        self.assertEqual(missing.status_code, 400)
        stale = self.client.post(f"{url}checkout/", {
            "accept_terms": True, "proposal_fingerprint": displayed["proposal_fingerprint"],
        }, format="json")
        self.assertEqual(stale.status_code, 409)
        self.assertEqual(stale.data["code"], "proposal_changed")
        retrieve_session.assert_not_called()
        create_session.assert_not_called()
        project.refresh_from_db()
        self.assertIsNone(project.terms_accepted_at)
        self.assertIsNone(project.stripe_checkout_session_id)

        create_session.return_value = SimpleNamespace(id="cs_test_fresh", url="https://checkout.stripe.test/fresh")
        fresh = self.client.post(f"{url}checkout/", {
            "accept_terms": True, "proposal_fingerprint": revised["proposal_fingerprint"],
        }, format="json")
        self.assertEqual(fresh.status_code, 200)
        project.refresh_from_db()
        self.assertEqual(project.checkout_proposal_fingerprint, revised["proposal_fingerprint"])
        self.assertIsNotNone(project.terms_accepted_at)

    @override_settings(WEBSITE_SERVICE_STRIPE_LIVE_ENABLED=False)
    @patch("stripe.checkout.Session.create")
    def test_checkout_key_gate_with_live_disabled(self, create_session):
        for prefix, status in (("sk_test_", 200), ("rk_test_", 200), ("sk_live_", 400), ("rk_live_", 400)):
            with self.subTest(prefix=prefix), override_settings(STRIPE_SECRET_KEY=f"{prefix}fixture"):
                project = WebsiteServiceProject.objects.get(pk=self.create()["id"])
                self.prepare_checkout(project, session_id=None)
                create_session.reset_mock()
                create_session.return_value = SimpleNamespace(
                    id=f"cs_test_{project.pk}", url="https://checkout.stripe.test/session"
                )
                response = self.client.post(
                    f"{self.base}{project.pk}/checkout/", {"accept_terms": True, "proposal_fingerprint": proposal_fingerprint(project)}, format="json"
                )
                self.assertEqual(response.status_code, status)
                if status == 200:
                    create_session.assert_called_once()
                else:
                    create_session.assert_not_called()
                    project.refresh_from_db()
                    self.assertIsNone(project.stripe_checkout_session_id)

    @override_settings(POSTMARK_SERVER_TOKEN="", SUPPORT_EMAIL="support@example.test")
    def test_checkout_webhook_is_idempotent_and_final_approval_never_publishes(self):
        project_data = self.create()
        project = WebsiteServiceProject.objects.get(pk=project_data["id"])
        project.status = "preview"
        project.preview_url = "https://preview.example.test"
        project.save(update_fields=["status", "preview_url"])
        session = self.prepare_checkout(project, session_id="cs_test_paid")
        with self.captureOnCommitCallbacks(execute=True):
            self.assertTrue(sync_checkout_completed(session))
        with self.captureOnCommitCallbacks(execute=True):
            self.assertTrue(sync_checkout_completed(session))
        project.refresh_from_db()
        self.assertEqual(project.payment_status, "paid")
        self.assertEqual(WebsiteServiceEvent.objects.filter(project=project, event_type="payment_confirmed").count(), 1)
        response = self.client.post(f"{self.base}{project.pk}/final-approval/")
        self.assertEqual(response.status_code, 200, response.data)
        project.refresh_from_db()
        self.assertIsNotNone(project.final_approved_at)
        self.assertEqual(project.live_url, "")
        self.assertEqual(project.status, "preview")

    def test_checkout_webhook_rejects_session_id_mismatch(self):
        project = WebsiteServiceProject.objects.get(pk=self.create()["id"])
        session = self.prepare_checkout(project)
        session["id"] = "cs_test_attacker"
        self.assertFalse(sync_checkout_completed(session))
        project.refresh_from_db()
        self.assertEqual(project.payment_status, "checkout")

    def test_checkout_webhook_rejects_amount_and_currency_mismatches(self):
        project = WebsiteServiceProject.objects.get(pk=self.create()["id"])
        session = self.prepare_checkout(project)
        wrong_amount = {**session, "amount_total": session["amount_total"] - 1}
        self.assertFalse(sync_checkout_completed(wrong_amount))
        wrong_currency = {**session, "currency": "cad"}
        self.assertFalse(sync_checkout_completed(wrong_currency))
        project.refresh_from_db()
        self.assertEqual(project.payment_status, "checkout")

    def test_checkout_webhook_requires_session_and_metadata_to_identify_same_project(self):
        first = WebsiteServiceProject.objects.get(pk=self.create()["id"])
        second = WebsiteServiceProject.objects.create(owner=self.other, business_name="Other website")
        session = self.prepare_checkout(first)
        session["metadata"] = {**session["metadata"], "website_service_project_id": str(second.pk)}
        self.assertFalse(sync_checkout_completed(session))
        first.refresh_from_db(); second.refresh_from_db()
        self.assertEqual(first.payment_status, "checkout")
        self.assertEqual(second.payment_status, "not_ready")

    def test_duplicate_or_mismatched_events_cannot_pay_another_project(self):
        first = WebsiteServiceProject.objects.get(pk=self.create()["id"])
        second = WebsiteServiceProject.objects.create(owner=self.other, business_name="Other website")
        valid = self.prepare_checkout(first)
        with self.captureOnCommitCallbacks(execute=True):
            self.assertTrue(sync_checkout_completed(valid))
        mismatched = {**valid, "metadata": {**valid["metadata"], "website_service_project_id": str(second.pk)}}
        self.assertFalse(sync_checkout_completed(mismatched))
        first.refresh_from_db(); second.refresh_from_db()
        self.assertEqual(first.payment_status, "paid")
        self.assertEqual(second.payment_status, "not_ready")
        self.assertEqual(WebsiteServiceEvent.objects.filter(project=first, event_type="payment_confirmed").count(), 1)

    def test_checkout_webhook_rejects_session_for_modified_proposal(self):
        project = WebsiteServiceProject.objects.get(pk=self.create()["id"])
        old_session = self.prepare_checkout(project)
        project.proposal_deliverables = "Changed scope with an additional page"
        project.proposal_sent_at = timezone.now()
        project.save(update_fields=["proposal_deliverables", "proposal_sent_at", "updated_at"])
        self.assertFalse(sync_checkout_completed(old_session))
        project.refresh_from_db()
        self.assertEqual(project.payment_status, "checkout")

    @override_settings(STRIPE_SECRET_KEY="sk_test_website", FRONTEND_URL="https://app.example.test")
    @patch("stripe.checkout.Session.retrieve")
    @patch("stripe.checkout.Session.create")
    def test_modified_proposal_creates_new_checkout_instead_of_reusing_old_session(self, create_session, retrieve_session):
        project = WebsiteServiceProject.objects.get(pk=self.create()["id"])
        self.prepare_checkout(project, session_id="cs_test_old")
        project.proposal_deliverables = "Changed and re-approved scope"
        project.proposal_sent_at = timezone.now()
        project.save(update_fields=["proposal_deliverables", "proposal_sent_at", "updated_at"])
        create_session.return_value = SimpleNamespace(id="cs_test_new", url="https://checkout.stripe.test/new")
        response = self.client.post(f"{self.base}{project.pk}/checkout/", {"accept_terms": True, "proposal_fingerprint": proposal_fingerprint(project)}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        retrieve_session.assert_not_called()
        create_session.assert_called_once()
        project.refresh_from_db()
        self.assertEqual(project.stripe_checkout_session_id, "cs_test_new")
        self.assertEqual(project.checkout_proposal_fingerprint, proposal_fingerprint(project))

    @override_settings(STRIPE_SECRET_KEY="sk_test_website", FRONTEND_URL="https://app.example.test")
    @patch("stripe.checkout.Session.expire")
    @patch("stripe.checkout.Session.create")
    def test_proposal_change_during_checkout_does_not_store_or_return_stale_session(self, create_session, expire_session):
        project = WebsiteServiceProject.objects.get(pk=self.create()["id"])
        self.prepare_checkout(project, session_id="cs_test_old")
        project.stripe_checkout_session_id = None
        project.checkout_proposal_fingerprint = ""
        project.save(update_fields=["stripe_checkout_session_id", "checkout_proposal_fingerprint"])

        def change_proposal(**kwargs):
            WebsiteServiceProject.objects.filter(pk=project.pk).update(
                proposal_deliverables="Scope changed during checkout",
                proposal_sent_at=timezone.now(),
            )
            return SimpleNamespace(id="cs_test_stale", url="https://checkout.stripe.test/stale")

        create_session.side_effect = change_proposal
        response = self.client.post(f"{self.base}{project.pk}/checkout/", {"accept_terms": True, "proposal_fingerprint": proposal_fingerprint(project)}, format="json")
        self.assertEqual(response.status_code, 409, response.data)
        project.refresh_from_db()
        self.assertIsNone(project.stripe_checkout_session_id)
        self.assertEqual(project.checkout_proposal_fingerprint, "")
        expire_session.assert_called_once_with("cs_test_stale", api_key="sk_test_website")

    @override_settings(STRIPE_SECRET_KEY="sk_test_website", FRONTEND_URL="https://app.example.test")
    @patch("stripe.checkout.Session.create")
    def test_concurrent_checkout_does_not_create_second_session(self, create_session):
        project = WebsiteServiceProject.objects.get(pk=self.create()["id"])
        self.prepare_checkout(project, session_id="cs_old")
        project.stripe_checkout_session_id = None
        project.checkout_proposal_fingerprint = ""
        project.checkout_attempt_token = "active-attempt"
        project.checkout_attempt_started_at = timezone.now()
        project.save(update_fields=["stripe_checkout_session_id", "checkout_proposal_fingerprint", "checkout_attempt_token", "checkout_attempt_started_at"])
        response = self.client.post(f"{self.base}{project.pk}/checkout/", {"accept_terms": True, "proposal_fingerprint": proposal_fingerprint(project)}, format="json")
        self.assertEqual(response.status_code, 400)
        create_session.assert_not_called()

    @override_settings(STRIPE_SECRET_KEY="sk_test_website", FRONTEND_URL="https://app.example.test")
    @patch("stripe.checkout.Session.expire")
    @patch("stripe.checkout.Session.create")
    def test_superseded_attempt_expires_orphaned_session(self, create_session, expire_session):
        project = WebsiteServiceProject.objects.get(pk=self.create()["id"])
        self.prepare_checkout(project, session_id="cs_old")
        project.stripe_checkout_session_id = None
        project.checkout_proposal_fingerprint = ""
        project.save(update_fields=["stripe_checkout_session_id", "checkout_proposal_fingerprint"])

        def supersede(**kwargs):
            WebsiteServiceProject.objects.filter(pk=project.pk).update(checkout_attempt_token="newer-attempt", checkout_attempt_started_at=timezone.now())
            return SimpleNamespace(id="cs_orphan", url="https://checkout.stripe.test/orphan")

        create_session.side_effect = supersede
        response = self.client.post(f"{self.base}{project.pk}/checkout/", {"accept_terms": True, "proposal_fingerprint": proposal_fingerprint(project)}, format="json")
        self.assertEqual(response.status_code, 400)
        expire_session.assert_called_once_with("cs_orphan", api_key="sk_test_website")
        project.refresh_from_db()
        self.assertIsNone(project.stripe_checkout_session_id)

    @override_settings(STRIPE_SECRET_KEY="sk_test_website", FRONTEND_URL="https://app.example.test")
    @patch("stripe.checkout.Session.retrieve")
    @patch("stripe.checkout.Session.create")
    def test_open_checkout_session_is_reused(self, create_session, retrieve_session):
        project = WebsiteServiceProject.objects.get(pk=self.create()["id"])
        self.prepare_checkout(project, session_id="cs_open")
        retrieve_session.return_value = SimpleNamespace(id="cs_open", url="https://checkout.stripe.test/open", status="open", payment_status="unpaid")
        response = self.client.post(f"{self.base}{project.pk}/checkout/", {"accept_terms": True, "proposal_fingerprint": proposal_fingerprint(project)}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["checkout_url"], "https://checkout.stripe.test/open")
        create_session.assert_not_called()

    def test_expired_checkout_cannot_later_mark_project_paid(self):
        project = WebsiteServiceProject.objects.get(pk=self.create()["id"])
        session = self.prepare_checkout(project, session_id="cs_expired")
        self.assertTrue(sync_checkout_unavailable(session, reason="expired"))
        self.assertFalse(sync_checkout_unavailable(session, reason="expired"))
        self.assertFalse(sync_checkout_completed(session))
        project.refresh_from_db()
        self.assertEqual(project.payment_status, "failed")
        self.assertIsNone(project.stripe_checkout_session_id)

    @override_settings(STRIPE_WEBHOOK_SECRET="whsec_test", POSTMARK_SERVER_TOKEN="", SUPPORT_EMAIL="support@example.test")
    @patch("stripe.Webhook.construct_event")
    def test_signed_webhook_updates_exact_project_once(self, construct_event):
        project = WebsiteServiceProject.objects.get(pk=self.create()["id"])
        session = self.prepare_checkout(project, session_id="cs_signed")
        construct_event.return_value = {"type": "checkout.session.completed", "data": {"object": session}}
        with self.captureOnCommitCallbacks(execute=True):
            first = self.client.post("/api/payments/webhooks/stripe/", b"{}", content_type="application/json", HTTP_STRIPE_SIGNATURE="test-signature")
        with self.captureOnCommitCallbacks(execute=True):
            duplicate = self.client.post("/api/payments/webhooks/stripe/", b"{}", content_type="application/json", HTTP_STRIPE_SIGNATURE="test-signature")
        self.assertEqual(first.status_code, 200)
        self.assertEqual(duplicate.status_code, 200)
        project.refresh_from_db()
        self.assertEqual(project.payment_status, "paid")
        self.assertEqual(WebsiteServiceEvent.objects.filter(project=project, event_type="payment_confirmed").count(), 1)

    @override_settings(STRIPE_WEBHOOK_SECRET="whsec_fixture", SUPPORT_EMAIL="support@example.test")
    @patch("projects.services.website_service.send_postmark_email", return_value=(True, ""))
    def test_signed_checkout_retries_failed_save_without_duplicate_email(self, send_email):
        project = WebsiteServiceProject.objects.get(pk=self.create()["id"])
        other = WebsiteServiceProject.objects.get(pk=self.create()["id"])
        session = self.prepare_checkout(project)
        self.prepare_checkout(other, session_id="cs_test_other")

        def deliver(session, *, signing_secret=b"whsec_fixture"):
            payload = json.dumps({
                "id": "evt_test_website",
                "object": "event",
                "type": "checkout.session.completed",
                "data": {"object": session},
            }).encode()
            timestamp = int(time.time())
            signed_payload = str(timestamp).encode() + b"." + payload
            digest = hmac.new(signing_secret, signed_payload, hashlib.sha256).hexdigest()
            return self.client.post(
                "/api/payments/webhooks/stripe/",
                payload,
                content_type="application/json",
                HTTP_STRIPE_SIGNATURE=f"t={timestamp},v1={digest}",
            )

        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(deliver(session, signing_secret=b"invalid").status_code, 400)
            self.assertEqual(deliver(dict(session, id="cs_test_unmatched")).status_code, 200)
            with patch.object(WebsiteServiceProject, "save", side_effect=OperationalError("temporary save failure")):
                self.assertEqual(deliver(session).status_code, 503)
        project.refresh_from_db()
        self.assertEqual(project.payment_status, "checkout")
        self.assertIsNone(project.paid_at)
        send_email.assert_not_called()
        self.assertFalse(WebsiteServiceEvent.objects.filter(project=project).exists())

        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(deliver(session).status_code, 200)
        project.refresh_from_db()
        self.assertEqual(project.payment_status, "paid")
        self.assertEqual(project.stripe_payment_intent_id, session["payment_intent"])
        paid_at = project.paid_at
        self.assertIsNotNone(paid_at)

        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(deliver(session).status_code, 200)
        project.refresh_from_db()
        other.refresh_from_db()
        self.assertEqual(project.paid_at, paid_at)
        self.assertEqual(other.payment_status, "checkout")
        self.assertCountEqual(
            [call.kwargs["to_email"] for call in send_email.call_args_list],
            [self.owner.email, "support@example.test"],
        )
        self.assertCountEqual(
            WebsiteServiceEvent.objects.filter(project=project).values_list("event_type", flat=True),
            ["payment_confirmed", "payment_confirmed_staff"],
        )

    @override_settings(POSTMARK_SERVER_TOKEN="test-token", SUPPORT_EMAIL="support@example.test")
    @patch("projects.services.website_service.send_postmark_email", side_effect=RuntimeError("provider unavailable"))
    def test_notification_failure_after_commit_does_not_roll_back_submission(self, send_email):
        project = self.create(description="Show our work", contact_details="Public business phone")
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(f'{self.base}{project["id"]}/submit/')
        self.assertEqual(response.status_code, 200, response.data)
        row = WebsiteServiceProject.objects.get(pk=project["id"])
        self.assertEqual(row.status, "review")
        self.assertEqual(send_email.call_count, 2)
        self.assertEqual(WebsiteServiceEvent.objects.filter(project=row, delivered=False).count(), 2)

    @patch("projects.services.website_service.send_website_notification")
    def test_rolled_back_transaction_does_not_deliver_notification(self, deliver):
        project = WebsiteServiceProject.objects.get(pk=self.create()["id"])
        with self.captureOnCommitCallbacks(execute=True):
            try:
                with transaction.atomic():
                    queue_website_notification(project, "test", "Test", "Test")
                    raise RuntimeError("roll back")
            except RuntimeError:
                pass
        deliver.assert_not_called()

    @override_settings(SUPPORT_EMAIL="approved-staff@example.test")
    @patch("projects.services.website_service.send_postmark_email", return_value=(True, "accepted"))
    def test_notifications_select_only_project_owner_or_configured_staff(self, send_email):
        project = WebsiteServiceProject.objects.get(pk=self.create()["id"])
        send_website_notification(project, "customer_test", "Customer", "Message", "customer")
        send_website_notification(project, "staff_test", "Staff", "Message", "staff")
        recipients = [call.kwargs["to_email"] for call in send_email.call_args_list]
        self.assertEqual(recipients, [self.owner.email, "approved-staff@example.test"])
        self.assertNotIn(self.other.email, recipients)

    def test_other_account_cannot_start_checkout_or_approve(self):
        project = self.create()
        self.client.force_authenticate(self.other)
        for action in ["checkout", "final-approval"]:
            self.assertEqual(self.client.post(f'{self.base}{project["id"]}/{action}/', {"accept_terms": True}, format="json").status_code, 404)
