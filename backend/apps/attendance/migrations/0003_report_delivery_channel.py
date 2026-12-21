from django.db import migrations, models


class Migration(migrations.Migration):
    """Adds the delivery channel (sms | whatsapp) so the commander can get both the SMS and the WhatsApp PDF without the
    "already sent" rule treating them as one. Existing rows are all SMS."""

    dependencies = [("attendance", "0002_report_delivery")]
    operations = [
        migrations.AddField(model_name="reportdelivery", name="channel", field=models.CharField(default="sms", max_length=10)),
        migrations.RemoveConstraint(model_name="reportdelivery", name="att_report_sent_once"),
        migrations.AddConstraint(model_name="reportdelivery", constraint=models.UniqueConstraint(
            condition=models.Q(("status", "sent")), fields=("report_date", "session", "org_unit", "recipient", "channel"),
            name="att_report_sent_once")),
    ]
