import uuid

from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("projects", "0337_website_service_checkout_attempt"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="WebsiteDraftRevision",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("status", models.CharField(max_length=12, db_index=True)),
                ("prompt", models.TextField(blank=True, max_length=8000)),
                ("bundle", models.BinaryField(default=bytes, editable=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("claimed_at", models.DateTimeField(null=True)),
                ("selected_at", models.DateTimeField(null=True)),
                ("approved_at", models.DateTimeField(null=True)),
                ("project", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="draft_revisions", to="projects.websiteserviceproject")),
                ("base", models.ForeignKey(null=True, on_delete=django.db.models.deletion.RESTRICT, to="projects.websitedraftrevision")),
                ("requested_by", models.ForeignKey(null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL)),
            ],
        ),
    ]
