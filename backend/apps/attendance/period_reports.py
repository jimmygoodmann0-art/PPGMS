"""Weekly attendance summary and monthly fines statement (PDF to the Guard commander on WhatsApp). Built only from saved
attendance records; fines follow the same rule as payroll (fines.fined_records)."""
from datetime import date, timedelta

from django.conf import settings

from apps.personnel.models import Personnel

from . import daily_pdf, daily_report, fines, notices, sms, trust, whatsapp
from .models import AttendanceRecord
from .report_lang import name_of, tr

KINDS = ("weekly", "monthly")


def period(kind, day):
    """(first day, last day). Weekly: the 7 days ending on `day`. Monthly: the 1st of `day`'s month up to `day`."""
    return (day - timedelta(days=6), day) if kind == "weekly" else (day.replace(day=1), day)


def default_day(kind):
    today = daily_report.local_now().date()
    return today if kind == "weekly" else date(today.year, today.month, 1) - timedelta(days=1)  # monthly: last month


def filename(kind, day):
    return f"ppg-{kind}-{day.isoformat()}.pdf"


def figures(unit, kind, day):
    start, end = period(kind, day)
    excused = fines.excused_reasons()
    amount = fines.fine_amount()
    fined = set(fines.fined_records(start, end, unit).values_list("pk", flat=True))
    records = (AttendanceRecord.objects.filter(org_unit__path__startswith=unit.path, report_date__gte=start, report_date__lte=end,
                                              status="absent", superseded_at__isnull=True)
               .select_related("personnel__rank", "org_unit", "reason"))
    horins = [u for u in daily_report.report_units() if u.code != "PPG"]
    people = {}
    for r in records:
        horin = next((h for h in horins if r.org_unit.path.startswith(h.path)), None)
        p = people.setdefault(r.personnel_id, {"person": r.personnel, "horin": horin, "absent": 0, "excused": 0, "fined": 0})
        p["absent"] += 1
        if r.reason_id and r.reason.code in excused:
            p["excused"] += 1
        if r.pk in fined:
            p["fined"] += 1
    rows = sorted(people.values(), key=lambda p: (-p["absent"], p["person"].service_number or ""))
    return {"start": start, "end": end, "amount": amount, "rows": rows, "horins": horins,
            "absences": sum(p["absent"] for p in rows), "excused": sum(p["excused"] for p in rows), "fined": sum(p["fined"] for p in rows)}


def _who(p):
    rank = p.rank.abbreviation or p.rank.name_en if p.rank else ""
    return f"{rank} {p.full_name}".strip()


def build(kind, day, unit):
    f = figures(unit, kind, day)
    money = daily_report._money
    total = f["amount"] * f["fined"]
    sections = [{"heading": tr("Summary"), "rows": [
        [tr("Absences"), str(f["absences"])], [tr("Excused absences"), str(f["excused"])],
        [tr("Unexcused absences"), str(f["absences"] - f["excused"])], [tr("Fined absences"), str(f["fined"])],
        [tr("Total fines"), f"${money(total)}"]]}]
    by_horin = []
    for h in f["horins"]:
        own = [p for p in f["rows"] if p["horin"] and p["horin"].pk == h.pk]
        by_horin.append([name_of(h), str(sum(p["absent"] for p in own)), f"${money(f['amount'] * sum(p['fined'] for p in own))}"])
    sections.append({"heading": tr("By Horin"), "columns": [tr("Horin"), tr("Absences"), tr("Fines")], "rows": by_horin})
    listed = [p for p in f["rows"] if (p["absent"] >= 2 if kind == "weekly" else p["fined"] > 0)]
    heading = tr("Repeat absentees (2 or more absences)") if kind == "weekly" else tr("Fines per soldier")
    section = {"heading": heading, "columns": [tr("Rank and name"), tr("Number"), tr("Horin"), tr("Absences"), tr("Unexcused"), tr("Amount")],
               "rows": [[_who(p["person"]), p["person"].service_number or "-", name_of(p["horin"]) if p["horin"] else "-", str(p["absent"]),
                         str(p["absent"] - p["excused"]), f"${money(f['amount'] * p['fined'])}"] for p in listed]
               or [[tr("None"), "", "", "", "", ""]]}
    if kind == "monthly":
        section["note"] = tr("Check this list before payroll.")
    sections.append(section)
    if kind == "monthly":
        people = Personnel.objects.filter(org_unit__path__startswith=unit.path)
        sections.append({"heading": "Presence checks before payroll", "note": "Flags for a person to review. Pay is not changed automatically.",
                         "columns": ["Rank and name", "Number", "Flags"],
                         "rows": [[_who(p), p.service_number or "-", ", ".join(c.replace("_", " ") for c in codes)]
                                  for p, codes in trust.flags(people)] or [["None", "", ""]]})
    title = (tr("Weekly attendance summary: {a} to {b}", a=f"{f['start']:%d %b}", b=f"{f['end']:%d %b %Y}") if kind == "weekly"
             else tr("Monthly fines statement: {month}", month=f"{f['start']:%m/%Y}"))
    org = getattr(settings, "ORG_NAME", "Puntland Presidential Guard")
    return trust.sealed_pdf(title, sections, unit_name=unit.name_en, base=daily_pdf.public_base(), org=org, footer=tr("{org} - confidential, for official use", org=org),
                     subtitle=tr("{unit}. Figures come only from saved attendance records and the personnel register. Prepared {when} Garowe time.",
                                 unit=name_of(unit), when=f"{daily_report.local_now():%Y-%m-%d %H:%M}"))


def run(kind, day=None, dry_run=False):
    """Send the weekly or monthly PDF to the Guard commander."""
    day = day or default_day(kind)
    unit = daily_report.report_unit_by_code("PPG")
    if unit is None:
        return []
    f = figures(unit, kind, day)
    title = (tr("Weekly attendance summary: {a} to {b}", a=f"{f['start']:%d %b}", b=f"{f['end']:%d %b}") if kind == "weekly"
             else tr("Monthly fines statement: {month}", month=f"{f['start']:%m/%Y}"))
    caption = tr("{title}: {a} absences, total fines ${f}.", title=title, a=f["absences"],
                 f=daily_report._money(f["amount"] * f["fined"]))
    people = daily_report.recipients_for(unit)
    if not people or not whatsapp.provider():
        return [{"unit": "PPG", "channel": "whatsapp", "recipient": "", "status": "skipped",
                 "detail": "no recipient with a phone number" if not people else "WhatsApp provider not configured"}]
    out = []
    for person, _ in people:
        if dry_run:
            out.append({"unit": "PPG", "channel": "whatsapp", "recipient": person.full_name, "status": "dry_run",
                        "pdf": filename(kind, day), "pdf_bytes": len(build(kind, day, unit)), "body": caption})
            continue
        ready = None if whatsapp.configured() else "WhatsApp provider not configured"
        if not ready and not daily_pdf.public_base():
            ready = "PPGMS_PUBLIC_URL is not set"

        def send(phone):
            build(kind, day, unit)  # fail early: never send a link to a report that cannot be built
            return whatsapp.send_document(phone, daily_pdf.signed_link(kind, day, "PPG"), filename(kind, day), caption,
                                          template=whatsapp.period_template())

        try:
            out.append(notices.deliver(kind, day, unit, person, "whatsapp", caption, send, ready))
        except sms.SmsError as exc:  # pragma: no cover - deliver() already records provider errors
            out.append({"unit": "PPG", "channel": "whatsapp", "recipient": person.full_name, "status": "failed", "detail": str(exc)})
    return out
