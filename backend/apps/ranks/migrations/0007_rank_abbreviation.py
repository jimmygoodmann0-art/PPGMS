from django.db import migrations, models


class Migration(migrations.Migration):
    """Adds an optional abbreviation to ranks (for example "G. Sare"). Additive and nullable-safe: blank by default."""

    dependencies = [("ranks", "0006_army_rank_categories")]
    operations = [
        migrations.AddField(model_name="rank", name="abbreviation", field=models.CharField(blank=True, default="", max_length=16),
                            preserve_default=False),
    ]
