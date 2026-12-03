from io import BytesIO
import os
from unittest.mock import patch
from zipfile import ZipFile

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework.test import APIClient

from .models_website_service import WebsiteDraftRevision, WebsiteServiceProject


def bundle(extra=None):
    stream = BytesIO()
    with ZipFile(stream, "w") as archive:
        archive.writestr("site/index.html", "<h1>Fictional draft</h1>")
        archive.writestr("review/qa.md", "Local QA")
        if extra:
            archive.writestr(extra, "invalid")
    return stream.getvalue()


@patch.dict(os.environ, {
    "WEBSITE_BUILD_AGENT_STAGING": "1",
    "WEBSITE_DRAFT_IMAGES_ENABLED": "1",
    "WEBSITE_DRAFT_WORKER_TOKEN": "test-token-with-at-least-32-characters",
})
@override_settings(CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}})
class PrivateDraftRevisionTests(TestCase):
    def setUp(self):
        users = get_user_model()
        self.staff = users.objects.create_superuser(
            email="draft-staff@example.com", password="test-password"
        )
        self.customer = users.objects.create_user(email="draft-customer@example.com")
        self.project = WebsiteServiceProject.objects.create(
            owner=self.customer, business_name="Fictional contractor", status="building"
        )
        self.workspace = reverse("admin:website-draft-workspace", args=[self.project.pk])
        self.claim = reverse("admin:website-draft-claim")
        self.token = {"HTTP_AUTHORIZATION": "Bearer test-token-with-at-least-32-characters"}

    def import_draft(self):
        self.client.force_login(self.staff)
        response = self.client.post(self.workspace, {
            "action": "import", "bundle": SimpleUploadedFile("draft.zip", bundle()),
        })
        self.assertEqual(response.status_code, 302)
        return self.project.draft_revisions.get()

    def test_revision_round_trip_and_restore(self):
        initial = self.import_draft()
        self.assertContains(self.client.get(self.workspace), "Request a revision")
        request = {"action": "revise", "version": initial.pk, "prompt": "Add a sample photo", "generate_images": "on"}
        self.client.post(self.workspace, request)
        self.client.post(self.workspace, request)
        revision = self.project.draft_revisions.exclude(pk=initial.pk).get()
        self.assertEqual(revision.base_id, initial.pk)
        def status():
            return self.client.get(self.workspace, {"revision_status": revision.pk}).json()["status"]

        self.assertContains(self.client.get(self.workspace), "Revision queued")
        self.assertEqual(status(), "queued")
        self.assertEqual(self.client.post(self.claim).status_code, 404)
        claimed = self.client.post(self.claim, **self.token)
        self.assertEqual(claimed.json()["brief"]["staff_revision_prompt"], "Add a sample photo")
        self.assertTrue(claimed.json()["brief"]["generate_images"])
        self.assertEqual(status(), "running")
        self.assertContains(self.client.get(self.workspace), "Revision building")
        self.assertEqual(self.client.post(self.claim, **self.token).status_code, 204)
        finish = reverse("admin:website-draft-finish", args=[revision.pk])
        for _ in range(2):
            self.assertEqual(self.client.post(finish, bundle(), content_type="application/zip",
                            HTTP_X_DRAFT_OUTCOME="ready", **self.token).status_code, 204)
        preview = reverse("admin:website-draft-file", args=[self.project.pk, revision.pk, "site/index.html"])
        self.assertEqual(status(), "ready")
        page = self.client.get(preview)
        self.assertContains(page, "Fictional draft")
        self.assertIn("sandbox allow-same-origin;", page["Content-Security-Policy"])
        self.assertIn("script-src 'none'", page["Content-Security-Policy"])
        self.assertIn("private", page["Cache-Control"])
        self.assertIn("no-store", page["Cache-Control"])
        self.client.post(self.workspace, {"action": "restore", "version": initial.pk})
        initial.refresh_from_db()
        revision.refresh_from_db()
        self.assertGreater(initial.selected_at, revision.selected_at)
        self.client.post(self.workspace, {"action": "approve", "version": initial.pk})
        initial.refresh_from_db()
        self.project.refresh_from_db()
        self.assertIsNotNone(initial.approved_at)
        self.assertIsNone(self.project.final_approved_at)
        self.assertFalse(self.project.preview_url)
        self.client.force_login(self.customer)
        self.assertEqual(self.client.get(preview).status_code, 302)

    def test_rejects_unsafe_archive_and_gates_workspace(self):
        self.client.force_login(self.staff)
        self.client.post(self.workspace, {
            "action": "import",
            "bundle": SimpleUploadedFile("draft.zip", bundle("site/../escape.html")),
        })
        self.assertFalse(WebsiteDraftRevision.objects.exists())
        with patch.dict(os.environ, {"WEBSITE_BUILD_AGENT_STAGING": "0"}):
            self.assertEqual(self.client.get(self.workspace).status_code, 404)
            self.assertEqual(self.client.post(self.claim, **self.token).status_code, 404)

    def test_send_approved_draft_to_project_owner(self):
        initial = self.import_draft()
        self.project.payment_status = "paid"
        self.project.save(update_fields=["payment_status"])
        send = {"action": "send_to_client", "version": initial.pk}
        self.client.post(self.workspace, send)
        self.project.refresh_from_db()
        self.assertFalse(self.project.preview_url)

        self.client.post(self.workspace, {"action": "approve", "version": initial.pk})
        with patch("projects.services.website_service.send_website_notification") as notify:
            with self.captureOnCommitCallbacks(execute=True):
                self.client.post(self.workspace, send)
                self.client.post(self.workspace, send)
            notify.assert_called_once()
        self.project.refresh_from_db()
        self.assertEqual(self.project.status, "preview")
        self.assertIsNone(self.project.final_approved_at)

        detail = reverse("projects:website-service-projects-detail", args=[self.project.pk])
        api = APIClient()
        api.force_authenticate(user=self.staff)
        self.assertEqual(api.get(detail).status_code, 404)
        api.force_authenticate(user=self.customer)
        preview = api.get(detail).json()["preview_url"]
        self.assertNotEqual(preview, self.project.preview_url)

        self.client.logout()
        self.assertEqual(self.client.get(self.project.preview_url).status_code, 404)
        page = self.client.get(preview)
        self.assertContains(page, "Fictional draft")
        self.assertIn("script-src 'none'", page["Content-Security-Policy"])
        self.assertEqual(self.client.get(preview.replace("/index.html", "/review/qa.md")).status_code, 404)

        self.project.preview_url = ""
        self.project.save(update_fields=["preview_url"])
        self.assertEqual(self.client.get(preview).status_code, 404)
