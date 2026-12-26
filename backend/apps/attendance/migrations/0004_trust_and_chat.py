import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    """Presence checks (ID card scans), report seals and pending WhatsApp roll calls. New tables only."""

    dependencies = [("attendance", "0003_report_delivery_channel"), ("personnel", "0012_strength_snapshot"),
                    ("organization", "0016_rename_branch_code_to_ppg")]
    operations = [
        migrations.CreateModel(name="PresenceCheck", options={"db_table": "attendance_presence_checks"}, fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("checked_by_username", models.CharField(max_length=150)),
            ("checked_at", models.DateTimeField(auto_now_add=True)),
            ("personnel", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="+", to="personnel.personnel"))]),
        migrations.AddIndex(model_name="presencecheck", index=models.Index(fields=["personnel", "checked_at"], name="att_presence_idx")),
        migrations.CreateModel(name="ReportSeal", options={"db_table": "attendance_report_seals"}, fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("code", models.CharField(max_length=32, unique=True)), ("title", models.CharField(max_length=200)),
            ("unit_name", models.CharField(max_length=200)), ("figures", models.JSONField(default=list)),
            ("sha256", models.CharField(db_index=True, max_length=64)), ("created_at", models.DateTimeField(auto_now_add=True))]),
        migrations.CreateModel(name="PendingRollCall", options={"db_table": "attendance_pending_rollcalls"}, fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("phone", models.CharField(max_length=20, unique=True)), ("day", models.DateField()), ("entries", models.JSONField()),
            ("created_at", models.DateTimeField(auto_now=True)),
            ("unit", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="+", to="organization.organizationalunit"))]),
    ]
