from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("projects", "0338_website_draft_revisions")]

    operations = [
        migrations.AddField(
            model_name="websitedraftrevision",
            name="generate_images",
            field=models.BooleanField(default=False),
        ),
    ]
