"""Attendance fines: a soldier who is absent without an accepted excuse is fined a fixed amount for that day, deducted from salary.

The fine is never stored separately. It is worked out, every time it is needed, from the soldier's CURRENT attendance record for
each day (an amended record replaces the old one), so correcting a wrong "absent" automatically removes the fine, and the monthly
payroll run, the afternoon SMS and any later check always agree. One soldier is fined at most once per day.

A day counts as fined when the current record is "absent" and the reason is empty or not one of the excused reasons. "On leave"
is never fined, and neither is a day nobody recorded (the commander is chased in the report instead).

Settings (environment): PPGMS_ATTENDANCE_FINES=0 switches fining off, PPGMS_ATTENDANCE_FINE_USD (default 5),
PPGMS_FINE_EXCUSED_REASONS (default "illness,official_duty"), PPGMS_ATTENDANCE_FINES_FROM (YYYY-MM-DD; when empty, fines start on the
day of the first afternoon report that was run (sent, or recorded as skipped because no SMS provider is set up yet), so nothing is ever charged for days before the system began reporting).
"""
import os
from collections import Counter
from datetime import date
from decimal import Decimal, InvalidOperation

from .models import AttendanceRecord, ReportDelivery

CURRENCY = "USD"


def enabled():
    return os.environ.get("PPGMS_ATTENDANCE_FINES", "1").strip().lower() not in ("0", "false", "no", "off")


def fine_amount():
    try:
        value = Decimal(os.environ.get("PPGMS_ATTENDANCE_FINE_USD", "5").strip() or "5")
    except InvalidOperation:
        return Decimal("5.00")
    return value.quantize(Decimal("0.01")) if value > 0 else Decimal("0.00")


def excused_reasons():
    raw = os.environ.get("PPGMS_FINE_EXCUSED_REASONS", "illness,official_duty")
    return {c.strip() for c in raw.split(",") if c.strip()}


def fines_start():
    """First day a fine can apply, or None while fining has not begun."""
    raw = os.environ.get("PPGMS_ATTENDANCE_FINES_FROM", "").strip()
    if raw:
        try:
            return date.fromisoformat(raw)
        except ValueError:
            return None
    first = (ReportDelivery.objects.filter(session="afternoon").exclude(status=ReportDelivery.Status.FAILED)
             .order_by("report_date").values_list("report_date", flat=True).first())
    return first


def fined_records(start, end, unit=None, first_override=None):
    """Current attendance records in [start, end] that carry a fine. `first_override` is the start day to assume when fining has not
    begun yet (the first afternoon report passes its own date, so that day already counts)."""
    if not enabled() or fine_amount() <= 0:
        return AttendanceRecord.objects.none()
    first = fines_start() or first_override
    if first is None:
        return AttendanceRecord.objects.none()
    start = max(start, first)
    if start > end:
        return AttendanceRecord.objects.none()
    qs = (AttendanceRecord.objects.filter(report_date__range=(start, end), superseded_at__isnull=True,
                                          status=AttendanceRecord.Status.ABSENT)
          .exclude(reason__code__in=excused_reasons()))
    if unit is not None:
        qs = qs.filter(org_unit__path__startswith=unit.path)
    return qs


def fine_days_by_person(start, end):
    """{personnel_id: number of fined days} for payroll."""
    return dict(Counter(fined_records(start, end).values_list("personnel_id", flat=True)))
