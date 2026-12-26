"""Roll call by WhatsApp. A listed sender texts who is away; the system repeats it back; nothing is saved until they answer YES.

Trust: Meta signs every webhook call with the app secret (checked), the sender's number must be listed in PPGMS_ROLLCALL_SENDERS
("+2526...=username;..."), and that account's own permissions decide which Horin it may record."""
import hashlib
import hmac
import os
import re
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.accounts import scope
from apps.accounts.models import User
from apps.audit.services import record as audit
from apps.leave.models import LeaveRequest
from apps.organization.models import OrganizationalUnit
from apps.personnel.models import Personnel
from apps.personnel.services import NOT_SERVING

from . import sms
from .models import AbsenceReason, AttendanceRecord, PendingRollCall
from .report_lang import tr

WORDS = {"ABSENT": "unexplained", "MAQAN": "unexplained", "SICK": "illness", "JIRO": "illness", "DUTY": "official_duty", "HAWL": "official_duty"}
EXPIRES = timedelta(minutes=30)


def signature_ok(body, header):
    secret = os.environ.get("PPGMS_WHATSAPP_APP_SECRET", "")
    if not secret or not header.startswith("sha256="):
        return False
    return hmac.compare_digest(header[7:], hmac.new(secret.encode(), body, hashlib.sha256).hexdigest())


def sender(phone):
    """The active account allowed to send roll calls from this number, or None."""
    for part in os.environ.get("PPGMS_ROLLCALL_SENDERS", "").split(";"):
        number, _, username = part.partition("=")
        if username.strip() and sms.normalize_phone(number) == phone:
            return User.objects.filter(username=username.strip(), is_active=True).first()
    return None


def _horin(user):
    mine = [u for u in OrganizationalUnit.objects.filter(unit_type__code="HORIN", active=True, parent__code__startswith="PPG")
            if scope.can(user, "attendance.record", unit=u)]
    return mine[0] if len(mine) == 1 else None


def _open_people(unit, day):
    done = AttendanceRecord.objects.filter(report_date=day, superseded_at__isnull=True).values("personnel_id")
    return list(Personnel.objects.filter(org_unit__path__startswith=unit.path).exclude(status__in=NOT_SERVING).exclude(pk__in=done))


def _match(token, people):
    t = token.upper()
    exact = [p for p in people if (p.service_number or "").upper() == t]
    found = exact or ([p for p in people if (p.service_number or "").upper().endswith(t)] if len(t) >= 3 else [])
    return found[0] if len(found) == 1 else None


def _help():
    return tr("To take the roll call send ALL if everyone is present, or ABSENT followed by the numbers. SICK and DUTY work the same way.")


def handle(phone, text):
    """The reply to one incoming message, or None for an unlisted sender (who is told nothing)."""
    user = sender(phone)
    if user is None:
        return None
    unit = _horin(user)
    if unit is None:
        return tr("Your account is not set up for exactly one Horin.")
    words = [w for w in re.split(r"[\s,;]+", text.strip()) if w]
    first = words[0].upper() if words else ""
    if first in ("NO", "MAYA"):
        PendingRollCall.objects.filter(phone=phone).delete()
        return tr("Cancelled. Nothing was saved.")
    if first in ("YES", "HAA"):
        return _confirm(user, unit, phone)
    day = timezone.localdate()
    people = _open_people(unit, day)
    if not people:
        return tr("Today's roll call is already complete.")
    marked, unknown, reason = {}, [], None
    if first not in ("ALL", "DHAMMAAN"):
        for w in words:
            if w.upper() in WORDS:
                reason = WORDS[w.upper()]
                continue
            person = _match(w, people) if reason else None
            if person:
                marked[person.pk] = reason
            elif reason:
                unknown.append(w)
        if unknown:
            return tr("Not found or already recorded: {list}. Nothing was saved.", list=", ".join(unknown[:5]))
        if not marked:
            return _help()
    on_leave = set(LeaveRequest.objects.filter(personnel__in=people, status="approved", start_date__lte=day, end_date__gte=day)
                   .values_list("personnel_id", flat=True))
    entries = [{"personnel": str(p.pk), "status": "absent" if p.pk in marked else "on_leave" if p.pk in on_leave else "present",
                "reason": marked.get(p.pk)} for p in people]
    PendingRollCall.objects.update_or_create(phone=phone, defaults={"unit": unit, "day": day, "entries": entries})
    names = ", ".join(f"{p.full_name} ({marked[p.pk]})" for p in people if p.pk in marked) or "-"
    count = lambda s: sum(1 for e in entries if e["status"] == s)
    return tr("Present {p}, Absent {a}, Leave {l}. Absent: {names}. Reply YES to save or NO to cancel.",
              p=count("present"), a=count("absent"), l=count("on_leave"), names=names)


def _confirm(user, unit, phone):
    from .views import _check_entry

    pending = PendingRollCall.objects.filter(phone=phone, unit=unit, day=timezone.localdate(),
                                             created_at__gte=timezone.now() - EXPIRES).first()
    if pending is None:
        return tr("There is nothing waiting to be saved. Send the roll call again.")
    reasons = {r.code: r for r in AbsenceReason.objects.filter(active=True)}
    still_open = {str(p.pk) for p in _open_people(unit, pending.day)}
    clean = []
    for entry in pending.entries:
        if entry["personnel"] in still_open:
            code, c = _check_entry(user, unit, entry, reasons)
            if code:
                return tr("Could not be saved ({code}). Use the app.", code=code)
            clean.append(c)
    try:
        with transaction.atomic():
            AttendanceRecord.objects.bulk_create([AttendanceRecord(
                personnel=c["person"], org_unit=c["person"].org_unit, report_date=pending.day, status=c["status"], reason=c["reason"],
                note="", reported_by_id=user.pk, reported_by_username=user.username) for c in clean])
            audit("attendance.recorded", actor=user, entity_type="attendance", entity_id=unit.pk,
                  metadata={"unit": unit.code, "date": pending.day.isoformat(), "count": len(clean), "via": "whatsapp"})
            pending.delete()
    except IntegrityError:
        return tr("Someone else recorded this day first.")
    return tr("Saved {n}.", n=len(clean))
