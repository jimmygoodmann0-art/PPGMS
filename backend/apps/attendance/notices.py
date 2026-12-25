"""Short notices: the 08:30 attendance reminder, the daily "leave requests are waiting" digest and the failed-send alert.

Each notice goes by WhatsApp (and SMS when an SMS provider is set), is logged in the same delivery log as the reports, and is sent
at most once per person, unit and day."""
import os

from apps.leave.models import LeaveRequest, RosterShift
from apps.personnel.models import Personnel
from apps.personnel.services import NOT_SERVING

from . import daily_report, sms, whatsapp
from .models import AttendanceRecord, ReportDelivery
from .report_lang import name_of, tr


def deliver(kind, day, unit, person, channel, body, send, ready):
    """Send once and log it. `send(phone)` does the sending; `ready` is None when it can be sent, else why not."""
    key = {"report_date": day, "session": kind, "org_unit": unit, "recipient": person, "channel": channel}
    row = {"unit": unit.code, "channel": channel, "recipient": person.full_name}
    if ReportDelivery.objects.filter(**key, status=ReportDelivery.Status.SENT).exists():
        return {**row, "status": "already_sent"}
    phone = sms.normalize_phone(person.phone)
    status, detail = ReportDelivery.Status.SENT, ""
    if not phone:
        status, detail = ReportDelivery.Status.SKIPPED, "no valid phone number"
    elif ready:
        status, detail = ReportDelivery.Status.SKIPPED, ready
    else:
        try:
            detail = send(phone) or ""
        except sms.SmsError as exc:
            status, detail = ReportDelivery.Status.FAILED, str(exc)[:300]
    fields = dict(recipient_name=person.full_name, phone_masked=sms.mask(phone), status=status, detail=detail, segments=1, body=body)
    prior = ReportDelivery.objects.filter(**key).exclude(status=ReportDelivery.Status.SENT).first()
    if prior:
        for k, v in fields.items():
            setattr(prior, k, v)
        prior.save()
    else:
        ReportDelivery.objects.create(**key, **fields)
    return {**row, "status": status, "detail": detail}


def notify(kind, day, unit, text, dry_run):
    """One notice to the unit's report recipients, on every channel that is switched on."""
    out = []
    people = daily_report.recipients_for(unit)
    if not people:
        return [{"unit": unit.code, "channel": "whatsapp", "recipient": "", "status": "skipped", "detail": "no recipient with a phone number"}]
    for person, _ in people:
        if dry_run:
            out.append({"unit": unit.code, "recipient": person.full_name, "status": "dry_run", "body": text})
            continue
        if whatsapp.provider():
            out.append(deliver(kind, day, unit, person, "whatsapp", text, lambda p: whatsapp.send_text(p, text),
                               None if whatsapp.configured() else "WhatsApp provider not configured"))
        if sms.configured():
            out.append(deliver(kind, day, unit, person, "sms", text, lambda p: sms.send_sms(p, sms.gsm_safe(text)), None))
    return out


def reminder(day, dry_run=False):
    """A Horin leader is reminded when nobody in the Horin has an attendance record for today."""
    out = []
    for unit in daily_report.report_units():
        if unit.code == "PPG":
            continue
        serving = Personnel.objects.filter(org_unit__path__startswith=unit.path).exclude(status__in=NOT_SERVING)
        recorded = AttendanceRecord.objects.filter(org_unit__path__startswith=unit.path, report_date=day, superseded_at__isnull=True)
        if serving.exists() and not recorded.exists():
            out += notify("reminder", day, unit, tr("Attendance reminder: nothing has been recorded today for {unit}. Please record it now.",
                                                     unit=name_of(unit)), dry_run)
    return out


def leave_alerts(day, dry_run=False):
    """Once a day: tell each Horin leader how many leave requests wait for a decision (requests outside a Horin go to the commander)."""
    units = daily_report.report_units()
    horins = [u for u in units if u.code != "PPG"]
    command = next((u for u in units if u.code == "PPG"), None)
    if command is None:
        return []
    groups = {}
    pending = LeaveRequest.objects.filter(status=LeaveRequest.Status.PENDING, org_unit__path__startswith=command.path,
                                          end_date__gte=day).select_related("personnel", "org_unit").order_by("start_date")
    for req in pending:
        unit = next((h for h in horins if req.org_unit.path.startswith(h.path)), command)
        groups.setdefault(unit.pk, (unit, []))[1].append(req)
    out = []
    for unit, reqs in groups.values():
        names = ", ".join(daily_report._short_name(r.personnel.full_name) for r in reqs[:3]) + (" ..." if len(reqs) > 3 else "")
        out += notify("leave", day, unit, tr("{n} leave request(s) waiting for a decision: {names}.", n=len(reqs), names=names), dry_run)
    return out


def _shift_hours():
    """Optional PPGMS_SHIFT_HOURS, for example "day=06:00-18:00;night=18:00-06:00". No hours are assumed when it is not set."""
    pairs = (part.partition("=") for part in os.environ.get("PPGMS_SHIFT_HOURS", "").split(";"))
    return {k.strip().lower(): v.strip() for k, _, v in pairs if k.strip() and v.strip()}


def duty_roster(day, dry_run=False):
    """The evening before: each person on the duty roster for `day` (not marked off) gets their own shift and post. Real sends
    happen only when PPGMS_ROSTER_MESSAGES=1; a dry run always shows what would go."""
    units = daily_report.report_units()
    command = next((u for u in units if u.code == "PPG"), None)
    if command is None:
        return []
    if not dry_run and os.environ.get("PPGMS_ROSTER_MESSAGES") != "1":
        return [{"unit": "PPG", "status": "off", "detail": "Set PPGMS_ROSTER_MESSAGES=1 to send duty messages."}]
    hours = _shift_hours()
    shifts = (RosterShift.objects.filter(duty_date=day, org_unit__path__startswith=command.path)
              .exclude(shift=RosterShift.Shift.OFF).exclude(personnel__status__in=NOT_SERVING)
              .select_related("personnel", "org_unit").order_by("org_unit__code", "personnel__service_number"))
    out = []
    for s in shifts:
        text = tr("Duty tomorrow {date}: {shift}.", date=f"{day:%d/%m}", shift=tr(s.shift + " shift"))
        if hours.get(s.shift):
            text += " " + tr("Time: {time}.", time=hours[s.shift])
        if s.post:
            text += " " + tr("Post: {post}.", post=s.post)
        if dry_run:
            out.append({"unit": s.org_unit.code, "recipient": s.personnel.full_name, "status": "dry_run", "body": text})
            continue
        if whatsapp.provider():
            out.append(deliver("roster", day, s.org_unit, s.personnel, "whatsapp", text, lambda p: whatsapp.send_text(p, text),
                               None if whatsapp.configured() else "WhatsApp provider not configured"))
        if sms.configured():
            out.append(deliver("roster", day, s.org_unit, s.personnel, "sms", text, lambda p: sms.send_sms(p, sms.gsm_safe(text)), None))
    return out


def problems(results):
    """Results that mean somebody did not get what they should have. A missing SMS provider is normal and is not a problem."""
    return [r for r in results if r.get("status") == "failed"
            or (r.get("status") == "skipped" and (r.get("channel") == "whatsapp" or "recipient with" in r.get("detail", "")))]


def alert_operator(results):
    """WhatsApp the operator (PPGMS_ALERT_PHONE) when something did not go out. Best effort: if WhatsApp itself is down this
    cannot arrive, which is why the scheduled job also fails so that GitHub sends an email."""
    bad = problems(results)
    phone = sms.normalize_phone(os.environ.get("PPGMS_ALERT_PHONE", ""))
    if not bad or not phone or not whatsapp.configured():
        return False
    listing = ", ".join(sorted({f"{daily_report._short_unit(r['unit'])} {r.get('channel', 'sms')}" for r in bad}))
    try:
        whatsapp.send_text(phone, tr("{n} report message(s) did not arrive today: {list}. Check the delivery log.", n=len(bad), list=listing))
    except sms.SmsError:
        return False
    return True
