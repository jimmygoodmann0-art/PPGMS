from django.db import migrations, models


class Migration(migrations.Migration):
    """Drops the district and police-station formation roles from the choices. Validation only: no database change."""

    dependencies = [("organization", "0016_rename_branch_code_to_ppg")]

    operations = [
        migrations.AlterField(
            model_name="unittype", name="formation_role",
            field=models.CharField(blank=True, choices=[
                ("ghq", "General Headquarters"), ("regional", "Regional command"), ("brigade", "Brigade"),
                ("battalion", "Battalion")], default="", max_length=10),
        ),
    ]
