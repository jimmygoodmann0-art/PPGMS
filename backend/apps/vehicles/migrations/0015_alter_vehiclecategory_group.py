from django.db import migrations, models


class Migration(migrations.Migration):
    """Drops the police vehicles group from the choices. Validation only: no database change."""

    dependencies = [("vehicles", "0014_merge_police_vehicles_group")]

    operations = [
        migrations.AlterField(
            model_name="vehiclecategory", name="group",
            field=models.CharField(choices=[
                ("utility", "Utility"), ("personnel_transport", "Personnel Transport"),
                ("general_transport", "General Transport"), ("protected_transport", "Protected Transport"),
                ("combat_vehicle", "Combat Vehicle"), ("other", "Other")], default="other", max_length=24),
        ),
    ]
