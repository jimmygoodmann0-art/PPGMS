"""Ghost-soldier protection (flags for review, signed ID cards) and verifiable reports (seals). Flags never change pay: a person
decides."""
import hashlib
import os
import secrets
from datetime import timedelta

from django.core import signing
from django.utils import timezone

from apps.core.pdf import NAVY_THEME, build_pdf
from apps.personnel.models import Personnel
from apps.personnel.services import NOT_SERVING

from . import sms
from .models import AttendanceRecord, PresenceCheck, ReportSeal

CARD_SALT = "ppgms.id.card"


def _days(name, default):
    try:
        return max(1, int(os.environ.get(name, "")))
    except ValueError:
        return default


def flags(people, today=None):
    """[(person, [codes])] for serving people in `people` (an already scoped queryset) who need checking."""
    today = today or timezone.localdate()
    present_since = today - timedelta(days=_days("PPGMS_PRESENT_DAYS", 14))
    verified_since = timezone.now() - timedelta(days=_days("PPGMS_VERIFY_DAYS", 30))
    serving = list(people.exclude(status__in=NOT_SERVING).select_related("rank", "org_unit"))
    ids = [p.pk for p in serving]
    recent = AttendanceRecord.objects.filter(personnel_id__in=ids, report_date__gte=present_since, superseded_at__isnull=True)
    present = set(recent.filter(status="present").values_list("personnel_id", flat=True))
    recording_units = set(recent.values_list("org_unit_id", flat=True))  # a unit that records nothing proves nothing about a person
    verified = set(PresenceCheck.objects.filter(personnel_id__in=ids, checked_at__gte=verified_since).values_list("personnel_id", flat=True))
    phones = {}
    for p in serving:
        n = sms.normalize_phone(p.phone)
        if n:
            phones[n] = phones.get(n, 0) + 1
    out = []
    for p in serving:
        codes = []
        if p.pk not in present and p.org_unit_id in recording_units:
            codes.append("never_present_recently")
        if p.pk not in verified:
            codes.append("not_verified_in_person")
        if phones.get(sms.normalize_phone(p.phone), 0) > 1:
            codes.append("shared_phone")
        if codes:
            out.append((p, codes))
    return sorted(out, key=lambda x: (-len(x[1]), x[0].service_number or ""))


# ---- ID cards -----------------------------------------------------------------------------------------------------------------
def card_token(person):
    """Signed and permanent. Raise PPGMS_CARD_EPOCH to cancel every printed card at once (then print new ones)."""
    return signing.dumps([str(person.pk), os.environ.get("PPGMS_CARD_EPOCH", "1")], salt=CARD_SALT, compress=True)


def read_card(token):
    try:
        pk, epoch = signing.loads(token, salt=CARD_SALT)
    except (signing.BadSignature, ValueError, TypeError):
        return None
    if epoch != os.environ.get("PPGMS_CARD_EPOCH", "1"):
        return None
    return Personnel.objects.select_related("rank", "org_unit").filter(pk=pk).first()


def cards_pdf(people, base):
    sections = []
    for p in people:
        rank = (p.rank.name_en if p.rank else "")
        sections.append({"heading": p.full_name, "rows": [["Rank", rank], ["Number", p.service_number or "-"], ["Unit", p.org_unit.name_en]],
                         "qr": f"{base}/card/{card_token(p)}"})
    return build_pdf("Identity cards", sections, org="Puntland Presidential Guard", footer="Scan to verify. Cut and laminate.",
                     theme=NAVY_THEME)  # same look as the cards already in use


# ---- verifiable reports -------------------------------------------------------------------------------------------------------
def sealed_pdf(title, sections, *, unit_name, base, **kwargs):
    """build_pdf plus a verification QR; records the file's fingerprint. Without a public address there is no seal."""
    if not base:
        return build_pdf(title, sections, **kwargs)
    code = secrets.token_hex(12)
    url = f"{base}/api/v1/verify/{code}/"
    stamp = {"heading": "Verify this report", "rows": [["Code", code]], "qr": url}
    pdf = build_pdf(title, [*sections, stamp], **kwargs)
    figures = [[str(a), str(b)] for a, b in (sections[0].get("rows", []) if sections else [])]
    ReportSeal.objects.create(code=code, title=title[:200], unit_name=unit_name[:200], figures=figures, sha256=hashlib.sha256(pdf).hexdigest())
    return pdf
