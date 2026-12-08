from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("projects", "0338_website_quote_snapshot")]

    operations = [
        migrations.AddField(model_name="websiteserviceproject", name="proposal_pricing",
                            field=models.JSONField(blank=True, default=dict)),
        migrations.AddField(model_name="websiteserviceproject", name="accepted_pricing",
                            field=models.JSONField(blank=True, default=dict)),
        migrations.AddField(model_name="websiteserviceproject", name="paid_amount_cents",
                            field=models.PositiveIntegerField(blank=True, null=True)),
    ]
