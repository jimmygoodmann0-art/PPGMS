"""The complete daily attendance report as a PDF, for the Guard commander (whole Guard) and for each Horin leader (their Horin only), sent by
WhatsApp; the SMS stays short.

Built only from saved attendance records and the personnel register, exactly like the SMS figures, with names, ranks, units,
reasons and the fine status of every absent soldier. Standard library PDF writer (apps.core.pdf); nothing is stored."""
import os

from django.conf import settings
from django.core import signing

from apps.core.pdf import build_pdf
from apps.organization.models import OrganizationalUnit
from apps.personnel.models import Personnel
from apps.personnel.services import NOT_SERVING

from . import daily_report, fines
from .models import AttendanceRecord


def _rank(p):
    r = p.rank
    return (r.abbreviation or r.name_en or r.name_so) if r else ""


def _unit_label(code):
    return daily_report._short_unit(code)


def _horin_of(unit, horins):
    """The Horin (code) a unit sits in, or the unit's own code."""
    for h in horins:
        if unit.path.startswith(h.path):
            return h
    return None


def filename(day, session, unit_code="PPG"):
    return f"{unit_code.lower()}-attendance-{day.isoformat()}-{session}.pdf"


def build(session, day, unit=None):
    """PDF bytes for `unit` (default: the whole Guard command) on `day`."""
    unit = unit or OrganizationalUnit.objects.get(code="PPG")
    amount = fines.fine_amount()
    fig = daily_report.figures(unit, day)
    excused_codes = fines.excused_reasons()
    fined_ids = set(fines.fined_records(day, day, unit, first_override=day if session == "afternoon" else None)
                    .values_list("pk", flat=True))
    final = session == "afternoon"
    people = (Personnel.objects.filter(org_unit__path__startswith=unit.path).exclude(status__in=NOT_SERVING)
              .select_related("rank", "org_unit"))
    recs = {r.personnel_id: r for r in AttendanceRecord.objects.filter(
        org_unit__path__startswith=unit.path, report_date=day, superseded_at__isnull=True).select_related("reason", "personnel__rank", "org_unit")}
    horins = list(OrganizationalUnit.objects.filter(path__startswith=unit.path, unit_type__code="HORIN", active=True).order_by("code"))

    summary = [["Serving", str(fig["serving"])], ["Present", str(fig["present"])], ["Absent", str(fig["absent"])],
               ["On leave", str(fig["on_leave"])], ["Attendance not recorded", str(fig["not_recorded"])]]
    if fig["suspended"] or fig["jailed"]:
        summary.append(["Suspended / jailed", f"{fig['suspended']} / {fig['jailed']}"])
    if fines.enabled() and amount > 0:
        n = len(fined_ids)
        summary.append(["Fined today" if final else "Unexcused absent (fined at close of day)",
                        f"{n} x ${amount} = ${amount * n}" if final else str(n)])
    sections = [{"heading": "Summary", "rows": summary}]

    # Per Horin and per unit under it
    rows = []
    for u in OrganizationalUnit.objects.filter(path__startswith=unit.path, active=True).order_by("path"):
        f = daily_report.figures(u, day)
        own = people.filter(org_unit=u).count()
        if not f["serving"]:
            continue
        label = u.name_en or _unit_label(u.code)
        rows.append([f"{label} ({_unit_label(u.code)})" + ("" if own else " - totals"), str(f["serving"]), str(f["present"]),
                     str(f["absent"]), str(f["on_leave"]), str(f["not_recorded"])])
    sections.append({"heading": "By Horin and unit (each line includes every unit below it)",
                     "columns": ["Unit", "Serving", "Present", "Absent", "Leave", "Not rec."], "rows": rows})

    # Absent soldiers, grouped by Horin, with the fine status
    absent_rows = []
    for rec in sorted((r for r in recs.values() if r.status == "absent" and r.personnel.status not in NOT_SERVING),
                      key=lambda r: ((_horin_of(r.org_unit, horins).code if _horin_of(r.org_unit, horins) else ""), r.personnel.service_number or "")):
        p = rec.personnel
        reason = rec.reason.name_en if rec.reason_id else "No reason given"
        if rec.reason_id and rec.reason.code in excused_codes:
            state = "Excused"
        elif rec.pk in fined_ids:
            state = f"FINED ${amount}"
        elif fines.enabled() and amount > 0:
            state = "Fine not started" if fines.fines_start() is None or fines.fines_start() > day else "Fine at close of day"
        else:
            state = "-"
        h = _horin_of(rec.org_unit, horins)
        absent_rows.append([f"{_rank(p)} {p.full_name}", p.service_number or "-", (h.name_en if h else _unit_label(rec.org_unit.code)),
                            _unit_label(rec.org_unit.code), f"{reason}. {state}"])
    sections.append({"heading": f"Absent ({len(absent_rows)})", "note": "Name, number, Horin, unit, reason and fine status.",
                     "columns": ["Rank and name", "Number", "Horin", "Unit", "Reason / fine"], "rows": absent_rows or [["None", "", "", "", ""]]})

    leave_rows = [[f"{_rank(r.personnel)} {r.personnel.full_name}", r.personnel.service_number or "-", _unit_label(r.org_unit.code)]
                  for r in sorted((r for r in recs.values() if r.status == "on_leave"), key=lambda r: r.personnel.service_number or "")]
    if leave_rows:
        sections.append({"heading": f"On leave, recorded ({len(leave_rows)})", "columns": ["Rank and name", "Number", "Unit"], "rows": leave_rows})

    pending = [p for p in people if p.pk not in recs and p.status == Personnel.Status.ACTIVE]
    if pending:
        sections.append({"heading": f"Attendance not recorded ({len(pending)})",
                         "note": "Serving and active, with no attendance record for the day (some may be on approved leave that was not entered).",
                         "columns": ["Rank and name", "Number", "Unit"],
                         "rows": [[f"{_rank(p)} {p.full_name}", p.service_number or "-", _unit_label(p.org_unit.code)]
                                  for p in sorted(pending, key=lambda p: p.service_number or "")]})
    held = [p for p in people if p.status in (Personnel.Status.SUSPENDED, Personnel.Status.JAILED)]
    if held:
        sections.append({"heading": f"Suspended or jailed ({len(held)})", "columns": ["Rank and name", "Number", "Status"],
                         "rows": [[f"{_rank(p)} {p.full_name}", p.service_number or "-", p.status.title()] for p in held]})
    if fig["silent_units"]:
        sections.append({"heading": "Units that recorded no attendance",
                         "rows": [[_unit_label(c), "no record"] for c in fig["silent_units"]]})

    org = getattr(settings, "ORG_NAME", "Puntland Presidential Guard")
    return build_pdf(
        f"Daily attendance report: {day:%A %d %B %Y} ({'final, afternoon' if final else 'morning, so far'})", sections, org=org,
        subtitle=f"{unit.name_en}. Figures come only from saved attendance records and the personnel register. "
                 f"Prepared {daily_report.local_now():%Y-%m-%d %H:%M} Garowe time.",
        footer=f"{org} - confidential, for official use")


# ---- the private link the WhatsApp provider fetches the PDF from --------------------------------------------------------------
LINK_SALT = "ppgms.attendance.pdf"
LINK_MAX_AGE = 48 * 3600  # seconds; the link stops working after two days


def public_base():
    return (os.environ.get("PPGMS_PUBLIC_URL") or os.environ.get("RENDER_EXTERNAL_URL") or "").strip().rstrip("/")


def signed_link(session, day, unit_code="PPG"):
    """HTTPS link to this day's PDF for one unit (the whole Guard, or one Horin), signed with the server's secret key and valid for
    48 hours. It carries no names."""
    token = signing.dumps({"s": session, "d": day.isoformat(), "u": unit_code}, salt=LINK_SALT)
    return f"{public_base()}/api/v1/internal/attendance-reports/pdf/{token}/"


def read_token(token):
    """(session, date, unit code) from a link token, or None when it is forged, damaged or older than 48 hours."""
    from datetime import date
    try:
        data = signing.loads(token, salt=LINK_SALT, max_age=LINK_MAX_AGE)
        if data["s"] not in daily_report.SESSIONS:
            return None
        return data["s"], date.fromisoformat(data["d"]), str(data.get("u") or "PPG")
    except (signing.BadSignature, KeyError, ValueError, TypeError):
        return None
