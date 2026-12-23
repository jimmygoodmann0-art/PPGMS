"""Morning and afternoon attendance report by SMS to the leader of each Horin and to the commander of the Guard (PPG).

* A Horin leader gets the figures for his own Horin and everything under it; the PPG commander gets the whole Guard, Horin by Horin.
* Morning = attendance recorded so far today. Afternoon = the day's closing figures, including who is fined.
* Figures come only from saved attendance records and the personnel register. Nothing is typed in.
* Safe to run again: a recipient who already received a given day's session is skipped.

Recipients: set PPGMS_REPORT_RECIPIENTS="PPG=SERVICE_NO;PPG-HORIN-ESCORT=NO1,NO2;PPG-HORIN-RESERVE=NO3" to name them. Without it, the most
senior active person (with a phone number) directly in that unit is used, which is normally the unit's head.
"""
import os
from datetime import datetime
from zoneinfo import ZoneInfo

from apps.audit.services import record as audit
from apps.leave import services as leave_services
from apps.organization.models import OrganizationalUnit
from apps.personnel.models import Personnel
from apps.personnel.services import NOT_SERVING

from . import fines, sms, whatsapp
from .models import AttendanceRecord, ReportDelivery
from .report_lang import tr

SESSIONS = ("morning", "afternoon")
MAX_SEGMENTS = 3
MAX_CHARS = 153 * MAX_SEGMENTS


def local_now():
    return datetime.now(ZoneInfo(os.environ.get("PPGMS_ATTENDANCE_TZ", "Africa/Mogadishu") or "UTC"))


def report_units():
    """The Guard command and each Horin, in that order."""
    units = [u for u in OrganizationalUnit.objects.filter(branch__code="PPG", active=True).order_by("path")
             if u.code == "PPG" or (u.code.startswith("PPG-HORIN-") and u.code.count("-") == 2)]
    return units


def report_unit_by_code(code):
    """One of the report units (the Guard command or a Horin) by code, else None: a link can never ask for any other unit."""
    return next((u for u in report_units() if u.code == code), None)


def _env_recipients():
    out = {}
    for part in os.environ.get("PPGMS_REPORT_RECIPIENTS", "").split(";"):
        if "=" in part:
            code, numbers = part.split("=", 1)
            out[code.strip().upper()] = [n.strip() for n in numbers.split(",") if n.strip()]
    return out


def recipients_for(unit):
    """[(Personnel, role label)] for one report unit."""
    label = "Commander" if unit.code == "PPG" else "Horin leader"
    named = _env_recipients().get(unit.code)
    if named:
        wanted = {n.lower() for n in named}
        return [(p, label) for p in Personnel.objects.filter(status=Personnel.Status.ACTIVE).select_related("rank")
                if (p.service_number or "").lower() in wanted]
    pool = (Personnel.objects.filter(org_unit=unit, status=Personnel.Status.ACTIVE).select_related("rank")
            .order_by("-rank__sort_order", "service_number")[:25])
    for p in pool:
        if sms.normalize_phone(p.phone):
            return [(p, label)]
    return []


def figures(unit, day):
    serving = Personnel.objects.filter(org_unit__path__startswith=unit.path).exclude(status__in=NOT_SERVING)
    serving_ids = set(serving.values_list("pk", flat=True))
    recs = [r for r in AttendanceRecord.objects.filter(org_unit__path__startswith=unit.path, report_date=day, superseded_at__isnull=True)
            .select_related("personnel", "reason", "org_unit") if r.personnel_id in serving_ids]
    n = {s: sum(1 for r in recs if r.status == s) for s in ("present", "absent", "on_leave")}
    leave_unrecorded = leave_services.unrecorded_leave_days(serving, day, day, AttendanceRecord)
    on_leave = n["on_leave"] + leave_unrecorded
    total = len(serving_ids)
    excused = fines.excused_reasons()
    absent = [{"number": r.personnel.service_number or "-", "name": r.personnel.full_name, "unit": r.org_unit.code,
               "excused": bool(r.reason_id and r.reason.code in excused)} for r in recs if r.status == "absent"]
    absent.sort(key=lambda a: a["number"])
    by_unit = {}
    for pid, uid in serving.values_list("pk", "org_unit_id"):
        by_unit.setdefault(uid, [0, 0])[0] += 1
    for r in recs:
        by_unit.setdefault(r.org_unit_id, [0, 0])[1] += 1
    silent = sorted(OrganizationalUnit.objects.get(pk=uid).code for uid, (people, recorded) in by_unit.items() if people and not recorded)
    return {"unit": unit, "serving": total, "present": n["present"], "absent": n["absent"], "on_leave": on_leave,
            "not_recorded": max(0, total - n["present"] - n["absent"] - on_leave), "absent_list": absent, "silent_units": silent,
            "suspended": serving.filter(status=Personnel.Status.SUSPENDED).count(),
            "jailed": serving.filter(status=Personnel.Status.JAILED).count()}


def _money(value):
    """5.00 -> 5, 12.50 -> 12.5"""
    text = f"{value:f}"
    return text.rstrip("0").rstrip(".") if "." in text else text


def _short_name(full):
    parts = full.split()
    return parts[0] + (f" {parts[-1][0]}." if len(parts) > 1 else "")


def _short_unit(code):
    return code[4:] if code.startswith("PPG-") else code


def _title(unit):
    return tr("PPG (whole Guard)") if unit.code == "PPG" else unit.code.replace("PPG-", "").replace("-", " ")


def fine_lines(unit, day, session):
    """(people fined or at risk, total amount) for the day. On the first afternoon fining begins that day."""
    qs = fines.fined_records(day, day, unit, first_override=day if session == "afternoon" else None)
    count = qs.count()
    return count, fines.fine_amount() * count


def compose(session, day, unit, fig, fine_count, fine_total):
    amount = fines.fine_amount()
    head = tr("PPG {session} ATTENDANCE", session=tr(session).upper()) + f" {day:%a %d %b}" + (tr(" (final)") if session == "afternoon" else tr(" (so far)"))
    lines = [head, f"{_title(unit)}: " + tr("{n} serving", n=fig['serving']),
             tr("Present {p}, Absent {a}, Leave {l}, Not recorded {n}", p=fig['present'], a=fig['absent'], l=fig['on_leave'], n=fig['not_recorded'])]
    if fig["suspended"] or fig["jailed"]:
        lines.append(tr("Suspended {s}, Jailed {j}", s=fig['suspended'], j=fig['jailed']))
    if unit.code == "PPG":
        for sub in report_units():
            if sub.code != "PPG":
                f = figures(sub, day)
                lines.append(f"{_short_unit(sub.code)}: P{f['present']} A{f['absent']} L{f['on_leave']} N{f['not_recorded']}")
    if fines.enabled() and amount > 0:
        if session == "afternoon":
            lines.append(tr("Fined today: {c} x ${a} = ${t}", c=fine_count, a=_money(amount), t=_money(fine_total)) if fine_count else tr("Fined today: none"))
        elif fine_count:
            lines.append(tr("Unexcused absent: {c} (${a} fine each at close of day)", c=fine_count, a=_money(amount)))
    if fig["silent_units"] and session == "afternoon":
        lines.append(tr("No attendance recorded: ") + ", ".join(_short_unit(c) for c in fig["silent_units"][:6]))
    names = [f"{a['number']} {_short_name(a['name'])}{'*' if a['excused'] else ''}" for a in fig["absent_list"]]
    text = "\n".join(lines)
    if names and unit.code != "PPG":
        shown = names[:]
        while shown:
            more = " " + tr("(+{n} more)", n=len(names) - len(shown)) if len(shown) < len(names) else ""
            candidate = text + "\n" + tr("Absent: ") + "; ".join(shown) + more + ("\n" + tr("*excused") if any("*" in s for s in shown) else "")
            if len(sms.gsm_safe(candidate)) <= MAX_CHARS:
                return sms.gsm_safe(candidate)
            shown.pop()
        text += "\n" + tr("Absent: {n} (too many to list)", n=len(names))
    return sms.gsm_safe(text)[:MAX_CHARS]


def _whatsapp_pdf(session, day, unit, people, fig, dry_run, results):
    """The complete PDF report on WhatsApp: the whole Guard for the commander, one Horin for each Horin leader. The SMS stays short;
    the PDF carries the names."""
    from . import daily_pdf  # imported here: daily_pdf itself imports this module

    name = daily_pdf.filename(day, session, unit.code)
    caption = tr("{unit} {session} attendance {date}: Present {p}, Absent {a}, Leave {l}, Not recorded {n}. Full report attached.",
                 unit=_short_unit(unit.code), session=tr(session), date=f"{day:%a %d %b}", p=fig['present'], a=fig['absent'],
                 l=fig['on_leave'], n=fig['not_recorded'])
    for person, label in people:
        phone = sms.normalize_phone(person.phone)
        row = {"unit": unit.code, "channel": "whatsapp", "recipient": f"{person.full_name} ({label})"}
        if dry_run:
            pdf = daily_pdf.build(session, day, unit)  # proves the PDF builds; nothing is sent and the link is not shown
            results.append({**row, "status": "dry_run", "phone": sms.mask(phone) or "no valid number", "pdf": name, "pdf_bytes": len(pdf),
                            "whatsapp_ready": whatsapp.configured()})
            continue
        key = {"report_date": day, "session": session, "org_unit": unit, "recipient": person, "channel": "whatsapp"}
        if ReportDelivery.objects.filter(**key, status=ReportDelivery.Status.SENT).exists():
            results.append({**row, "status": "already_sent"})
            continue
        status, detail = ReportDelivery.Status.SENT, ""
        if not phone:
            status, detail = ReportDelivery.Status.SKIPPED, "no valid phone number"
        elif not whatsapp.configured():
            status, detail = ReportDelivery.Status.SKIPPED, "WhatsApp provider not configured"
        elif not daily_pdf.public_base():
            status, detail = ReportDelivery.Status.SKIPPED, "PPGMS_PUBLIC_URL is not set"
        else:
            try:
                daily_pdf.build(session, day, unit)  # fail early (and never send a link to a report that cannot be built)
                detail = whatsapp.send_document(phone, daily_pdf.signed_link(session, day, unit.code), name, caption) or ""
            except sms.SmsError as exc:
                status, detail = ReportDelivery.Status.FAILED, str(exc)[:300]
        prior = ReportDelivery.objects.filter(**key).exclude(status=ReportDelivery.Status.SENT).first()
        fields = dict(recipient_name=person.full_name, phone_masked=sms.mask(phone), status=status, detail=detail, segments=1,
                      body=f"PDF {name}")
        if prior:
            for k, v in fields.items():
                setattr(prior, k, v)
            prior.save()
        else:
            ReportDelivery.objects.create(**key, **fields)
        results.append({**row, "status": status, "detail": detail})


def run(session, day=None, dry_run=False):
    """Build and send the session's reports. Returns one dict per (unit, recipient)."""
    if session not in SESSIONS:
        raise ValueError("session must be morning or afternoon")
    day = day or local_now().date()
    results = []
    for unit in report_units():
        people = recipients_for(unit)
        if not people:
            results.append({"unit": unit.code, "recipient": "", "status": "skipped", "detail": "no recipient with a phone number"})
            continue
        fig = figures(unit, day)
        count, total = fine_lines(unit, day, session)
        body = compose(session, day, unit, fig, count, total)
        for person, label in people:
            phone = sms.normalize_phone(person.phone)
            row = {"unit": unit.code, "recipient": f"{person.full_name} ({label})", "segments": sms.segments(body)}
            if dry_run:
                results.append({**row, "status": "dry_run", "phone": sms.mask(phone) or "no valid number", "body": body})
                continue
            key = {"report_date": day, "session": session, "org_unit": unit, "recipient": person, "channel": "sms"}
            if ReportDelivery.objects.filter(**key, status=ReportDelivery.Status.SENT).exists():
                results.append({**row, "status": "already_sent"})
                continue
            status, detail = ReportDelivery.Status.SENT, ""
            if not phone:
                status, detail = ReportDelivery.Status.SKIPPED, "no valid phone number"
            elif not sms.configured():
                status, detail = ReportDelivery.Status.SKIPPED, "SMS provider not configured"
            else:
                try:
                    detail = sms.send_sms(phone, body) or ""
                except sms.SmsError as exc:
                    status, detail = ReportDelivery.Status.FAILED, str(exc)[:300]
            prior = ReportDelivery.objects.filter(**key).exclude(status=ReportDelivery.Status.SENT).first()
            fields = dict(recipient_name=person.full_name, phone_masked=sms.mask(phone), status=status, detail=detail,
                          segments=row["segments"], body=body)
            if prior:
                for k, v in fields.items():
                    setattr(prior, k, v)
                prior.save()
            else:
                ReportDelivery.objects.create(**key, **fields)
            results.append({**row, "status": status, "detail": detail})
        if whatsapp.provider():  # opt-in: nothing happens until PPGMS_WHATSAPP_PROVIDER is set
            _whatsapp_pdf(session, day, unit, people, fig, dry_run, results)
    if not dry_run:
        counts = {}
        for r in results:
            counts[r["status"]] = counts.get(r["status"], 0) + 1
        audit("attendance.report_run", actor=None, entity_type="attendance_report", entity_id="",
              metadata={"date": day.isoformat(), "session": session, **counts})
    return results
