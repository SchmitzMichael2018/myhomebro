from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("projects", "0337_website_service_checkout_attempt")]
    operations = [
        migrations.AddField(
            model_name="websiteserviceproject",
            name="quote_snapshot",
            field=models.JSONField(blank=True, default=dict),
        ),
    ]
