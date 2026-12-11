from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("projects", "0338_website_quote_snapshot")]
    operations = [
        migrations.AddField(
            model_name="websiteserviceproject",
            name="business_locations",
            field=models.TextField(blank=True, max_length=2000),
        ),
    ]
