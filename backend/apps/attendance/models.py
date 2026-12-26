import uuid

from django.db import models

from apps.core.appendonly import AppendOnlyError


class AbsenceReason(models.Model):
    """Catalogue of absence reasons (data, editable). `requires_document` makes a supporting document mandatory for it."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=40, unique=True)
    name_en = models.CharField(max_length=120)
    name_so = models.CharField(max_length=120, blank=True)
    requires_document = models.BooleanField(default=False)
    active = models.BooleanField(default=True)
    version = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "attendance_absence_reasons"
        ordering = ["code"]


class AttendanceRecord(models.Model):
    """One soldier, one day. Attendance is NOT personnel status: an absent soldier never becomes Suspended or Jailed because
    of this table. Rows are never edited or deleted: an amendment writes a new row that supersedes the old one (reason required),
    and the old row stays as history."""

    class Status(models.TextChoices):
        PRESENT = "present"
        ABSENT = "absent"
        ON_LEAVE = "on_leave"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    personnel = models.ForeignKey("personnel.Personnel", on_delete=models.PROTECT, related_name="attendance")
    org_unit = models.ForeignKey("organization.OrganizationalUnit", on_delete=models.PROTECT, related_name="+")  # assignment at the time
    report_date = models.DateField()
    status = models.CharField(max_length=10, choices=Status.choices)
    reason = models.ForeignKey(AbsenceReason, null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    note = models.CharField(max_length=300, blank=True)
    document = models.ForeignKey("personnel.PersonnelDocument", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    reported_by_id = models.UUIDField(null=True, blank=True)
    reported_by_username = models.CharField(max_length=150, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)  # submission timestamp
    supersedes = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT, related_name="amendments")
    superseded_at = models.DateTimeField(null=True, blank=True)
    amend_reason = models.CharField(max_length=300, blank=True)

    class Meta:
        db_table = "attendance_records"
        ordering = ["-report_date", "personnel_id", "-created_at"]
        indexes = [models.Index(fields=["org_unit", "report_date"], name="attendance_unit_day_idx")]
        constraints = [
            models.UniqueConstraint(fields=["personnel", "report_date"], condition=models.Q(superseded_at__isnull=True),
                                    name="attendance_one_current_per_day"),
            models.CheckConstraint(condition=models.Q(status="absent") | models.Q(reason__isnull=True),
                                   name="attendance_reason_only_when_absent"),
        ]

    def delete(self, *args, **kwargs):
        raise AppendOnlyError("Attendance records cannot be deleted; amend them instead.")


class ReportDelivery(models.Model):
    """One SMS of the morning / afternoon attendance report to one recipient. Doubles as the "already sent" memory, so a repeated
    trigger (a retried scheduler, a manual re-run) never texts the same person the same report twice."""

    class Status(models.TextChoices):
        SENT = "sent"
        FAILED = "failed"
        SKIPPED = "skipped"  # no SMS provider configured, no usable phone number, or a dry run that was recorded

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    report_date = models.DateField()
    session = models.CharField(max_length=10)  # morning | afternoon | reminder | leave | weekly | monthly
    org_unit = models.ForeignKey("organization.OrganizationalUnit", on_delete=models.PROTECT, related_name="+")  # the unit the report covers
    recipient = models.ForeignKey("personnel.Personnel", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    recipient_name = models.CharField(max_length=200, blank=True)
    phone_masked = models.CharField(max_length=40, blank=True)  # never the full number
    status = models.CharField(max_length=10, choices=Status.choices)
    detail = models.CharField(max_length=300, blank=True)
    segments = models.PositiveSmallIntegerField(default=1)
    body = models.TextField(blank=True)
    channel = models.CharField(max_length=10, default="sms")  # sms | whatsapp (the PDF for the commander)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "attendance_report_deliveries"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["report_date", "session"], name="att_report_day_idx")]
        constraints = [
            models.UniqueConstraint(fields=["report_date", "session", "org_unit", "recipient", "channel"], condition=models.Q(status="sent"),
                                    name="att_report_sent_once"),
        ]


class PresenceCheck(models.Model):
    """A leader saw this person face to face and scanned their ID card."""
    personnel = models.ForeignKey("personnel.Personnel", on_delete=models.PROTECT, related_name="+")
    checked_by_username = models.CharField(max_length=150)
    checked_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "attendance_presence_checks"
        indexes = [models.Index(fields=["personnel", "checked_at"], name="att_presence_idx")]


class ReportSeal(models.Model):
    """Fingerprint of one issued PDF report, so anyone holding it can check that it is genuine. Holds counts only, no names."""
    code = models.CharField(max_length=32, unique=True)
    title = models.CharField(max_length=200)
    unit_name = models.CharField(max_length=200)
    figures = models.JSONField(default=list)
    sha256 = models.CharField(max_length=64, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "attendance_report_seals"


class PendingRollCall(models.Model):
    """A roll call sent by WhatsApp that waits for the sender to answer YES."""
    phone = models.CharField(max_length=20, unique=True)
    unit = models.ForeignKey("organization.OrganizationalUnit", on_delete=models.CASCADE, related_name="+")
    day = models.DateField()
    entries = models.JSONField()
    created_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "attendance_pending_rollcalls"
