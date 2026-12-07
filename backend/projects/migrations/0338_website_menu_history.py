from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("projects", "0337_website_service_checkout_attempt")]

    operations = [
        migrations.AddField(
            model_name="websitemenuevent",
            name="snapshot",
            field=models.JSONField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="websitemenuevent",
            name="restored_from",
            field=models.ForeignKey(
                blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                to="projects.websitemenuevent",
            ),
        ),
        migrations.AlterField(
            model_name="websitemenuevent",
            name="action",
            field=models.CharField(
                choices=[("saved", "Saved draft"), ("published", "Published"),
                         ("unpublished", "Unpublished"), ("restored", "Restored draft")],
                max_length=16,
            ),
        ),
    ]
