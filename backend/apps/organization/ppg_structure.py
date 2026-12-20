"""Puntland Presidential Guard (Ciidanka Madaxtooyada Puntland) organizational structure. Confirmed facts only.

Confirmed: the force is TWO Horin (working English: Platoon) -- one that accompanies the President and one in reserve --
under a commander and a deputy commander, both of rank Gaashaanle Sare. Nothing else is created: no regional commands,
brigades (Guuto), battalions (Urur), companies, squads, directorates, or separate Horin commanders. Anything further is added later by authorised administrators with
the normal tools.

Shape created (all data in the existing tables, idempotent, never deletes or renames administrator edits):
    System HQ
      PPG   "Ciidanka Madaxtooyada Puntland"   (command; unit type PPG_COMMAND; service-branch key ARMY, display name PPG)
        PPG-GAROWE   the capital city's Guard (the other three cities are added later as siblings)
          PPG-HORIN-ESCORT    Horin that accompanies the President   (Army unit type HORIN; may hold Koox and Unug below it)
        PPG-HORIN-RESERVE   Reserve Horin                          (Army unit type HORIN; may hold Koox and Unug below it)
(The names are working labels taken from the description given; administrators can rename them.)

Appointment TYPES (offices) are created, never appointments: no person is named or assigned here.
    TALIYE_PPG      commander of the whole Presidential Guard (all cities)
    KU_XIGEEN_PPG   deputy commander of the whole Guard
    TALIYE_HORIN    commander of a Horin (each Horin has its own leaders)
    KU_XIGEEN_HORIN deputy commander of a Horin
Appointments are stored apart from rank (personnel_command_appointments vs ranks). Both holders are expected to hold
Gaashaanle Sare, but that is a fact about the people, not a rule the appointment imposes.

The internal service-branch key stays "ARMY" so existing foreign keys, permissions and scoping keep working; only its
display names change (and only if an administrator has not already edited them).
"""
from django.db.models import F
from django.utils import timezone

PPG_COMMAND_CODE = "PPG"
# code, Somali working label, English working label
HORINS = [
    ("PPG-HORIN-ESCORT", "Horinka la socda Madaxweynaha", "Horin accompanying the President"),
    ("PPG-HORIN-RESERVE", "Horinka Kayd", "Reserve Horin"),
]
# One Koox per Horin (Army unit type KOOX, as supplied): code, parent Horin code, Somali and English working labels
KOOXES = [
    ("PPG-HORIN-ESCORT-K1", "PPG-HORIN-ESCORT", "Koox Firfircoon", "Active Koox"),
    ("PPG-HORIN-RESERVE-K1", "PPG-HORIN-RESERVE", "Koox Kayd", "Reserve Koox"),
]
# Sections of every Horin: the Army's standard battalion-level sections (same unit types, names and codes as the Army template), so
# the Guard matches the Army. suffix, unit type, Somali, English.
SECTIONS = [
    ("OPS", "URUR_HOWLGELIN", "Howlgelin", "Operations Section (Howlgelin)"),
    ("ADMIN", "URUR_XAFIIS", "Xafiiska", "Administrative Office (Xafiiska)"),
    ("FIN", "URUR_LACAG", "Maamulka Lacagta", "Finance Section (Maamulka Lacagta)"),
    ("SUPPLY", "URUR_SAAD", "Saadka", "Logistics and Supply Section (Saadka)"),
    ("MED", "URUR_CAAFIMAAD", "Xubinta Caafimaadka", "Medical Unit (Xubinta Caafimaadka)"),
]
LEGACY_HORIN_CODE = "PPG-HORIN"  # the earlier single-Horin build; renamed to the escort Horin, never duplicated
BRANCH_KEY = "ARMY"  # technical key, kept for backward compatibility
NAME_SO = "Ciidanka Madaxtooyada Puntland"
NAME_EN = "Puntland Presidential Guard"
SHORT = "PPGMS"
OLD_BRANCH_NAMES = {("Army", "Ciidanka Dhulka")}  # only these defaults are replaced

# code, Somali, English, tier, parent type code. Only the command is new: the Horin use the existing Army unit type HORIN,
# so each Horin can have Koox and Unug sub-units below it exactly as in the Army template (HORIN -> KOOX -> UNUG).
NEW_TYPES = [
    ("PPG_COMMAND", "Ciidanka Madaxtooyada", "Presidential Guard command", 1, None),
    ("PPG_CITY", "Ciidanka Madaxtooyada ee Magaalada", "Presidential Guard of a city", 2, "PPG_COMMAND"),
]
# The Guard exists in four cities. Only the capital's Guard is modelled for now; the other three are added later as siblings
# of this unit once their details are confirmed (nothing about them is assumed here).
CITY = ("PPG-GAROWE", "Ciidanka Madaxtooyada Puntland (Garoowe)", "Puntland Presidential Guard, capital city (Garowe)")
HORIN_TYPE = "HORIN"
OLD_HORIN_TYPE = "PPG_HORIN"  # used by an earlier build of this adaptation; its units are moved to HORIN
# code, role, Somali, English, unit type the office belongs to (working labels for the Horin offices; editable)
APPOINTMENTS = [
    # The Colonel (Gaashaanle Sare) and his deputy lead the whole Presidential Guard, in every city.
    ("TALIYE_PPG", "commander", "Taliyaha Ciidanka Madaxtooyada Puntland", "Commander of the Puntland Presidential Guard",
     "PPG_COMMAND"),
    ("KU_XIGEEN_PPG", "deputy", "Ku-xigeenka Taliyaha Ciidanka Madaxtooyada Puntland",
     "Deputy Commander of the Puntland Presidential Guard", "PPG_COMMAND"),
    ("TALIYE_HORIN", "commander", "Taliyaha Horinka", "Horin commander", HORIN_TYPE),
    ("KU_XIGEEN_HORIN", "deputy", "Ku-xigeenka Taliyaha Horinka", "Horin deputy commander", HORIN_TYPE),
]


def _ensure_section_types(UnitType, types, out, dry_run):
    """Use the Army's section unit types when they exist; create them (same codes) when they do not."""
    have = {t.code: t for t in UnitType.objects.filter(code__in=[c for _, c, *_ in SECTIONS])}
    for _, code, so, en in SECTIONS:
        if code in have:
            types[code] = have[code]
            continue
        out.append(("create_type", code))
        if not dry_run:
            types[code] = UnitType.objects.create(code=code, name_so=so, name_en=en, tier=7, parent_type=types.get(HORIN_TYPE))


def _reparent(OU, unit, new_parent):
    """Move a unit (and everything below it) under a new parent and rewrite the materialised paths of the whole subtree."""
    old = unit.path
    new = f"{new_parent.path}{unit.pk.hex}/"
    for u in OU.objects.filter(path__startswith=old):
        OU.objects.filter(pk=u.pk).update(path=new + u.path[len(old):])
    OU.objects.filter(pk=unit.pk).update(parent=new_parent)


def apply(OU, UnitType, ServiceBranch, AppointmentType, dry_run=True):
    """Return a list of (action, detail). Writes only when dry_run is False. Running it again changes nothing."""
    out = []
    branch = ServiceBranch.objects.filter(code=BRANCH_KEY).first()
    sys_hq = OU.objects.filter(level="headquarters").first()
    if branch is None or sys_hq is None:
        return [("blocked", "Service branch or system headquarters is missing; run seed_reference_data first.")]

    if (branch.name_en, branch.name_so) in OLD_BRANCH_NAMES:
        out.append(("rename_branch", f"{branch.code} -> {NAME_EN}"))
        if not dry_run:
            ServiceBranch.objects.filter(pk=branch.pk).update(name_en=NAME_EN, name_so=NAME_SO)

    types = {t.code: t for t in UnitType.objects.filter(code__in=[c for c, *_ in NEW_TYPES] + [HORIN_TYPE, OLD_HORIN_TYPE])}
    if HORIN_TYPE not in types:  # normally seeded by seed_reference_data
        out.append(("create_type", HORIN_TYPE))
        if not dry_run:
            types[HORIN_TYPE] = UnitType.objects.create(code=HORIN_TYPE, name_so="Horin", name_en="Horin", tier=6)
    for code, so, en, tier, parent in NEW_TYPES:
        if code in types:
            continue
        out.append(("create_type", code))
        if not dry_run:
            types[code] = UnitType.objects.create(code=code, name_so=so, name_en=en, tier=tier, parent_type=types.get(parent))
    if not dry_run and types["PPG_COMMAND"].formation_role == "":
        UnitType.objects.filter(pk=types["PPG_COMMAND"].pk).update(formation_role="ghq")

    cmd = OU.objects.filter(code=PPG_COMMAND_CODE).first()
    if cmd is None:
        out.append(("create_unit", PPG_COMMAND_CODE))
        if not dry_run:
            cmd = OU.objects.create(code=PPG_COMMAND_CODE, name_so=NAME_SO, name_en=NAME_EN, level="branch_command",
                                    parent=sys_hq, branch=branch, unit_type=types["PPG_COMMAND"])
    city = OU.objects.filter(code=CITY[0]).first()
    if city is None:
        out.append(("create_unit", CITY[0]))
        if not dry_run and cmd is not None:
            city = OU.objects.create(code=CITY[0], name_so=CITY[1], name_en=CITY[2], level="unit", parent=cmd,
                                     unit_type=types["PPG_CITY"])
    legacy = OU.objects.filter(code=LEGACY_HORIN_CODE).first()
    if legacy is not None and not OU.objects.filter(code=HORINS[0][0]).exists():
        out.append(("rename_unit", f"{LEGACY_HORIN_CODE} -> {HORINS[0][0]}"))
        if not dry_run:
            OU.objects.filter(pk=legacy.pk).update(code=HORINS[0][0], name_so=HORINS[0][1], name_en=HORINS[0][2])
    for code, so, en in HORINS:
        if OU.objects.filter(code=code).exists():
            continue
        out.append(("create_unit", code))
        if not dry_run and city is not None:
            OU.objects.create(code=code, name_so=so, name_en=en, level="unit", parent=city, unit_type=types[HORIN_TYPE])
    for code, *_ in HORINS:  # a Horin built earlier directly under the command moves under the capital's Guard
        unit = OU.objects.filter(code=code).first()
        if unit is not None and city is not None and unit.parent_id != city.pk:
            out.append(("move_unit", f"{code} -> {CITY[0]}"))
            if not dry_run:
                _reparent(OU, unit, city)
    for code, parent_code, so, en in KOOXES:
        if OU.objects.filter(code=code).exists():
            continue
        out.append(("create_unit", code))
        parent = OU.objects.filter(code=parent_code).first()
        if not dry_run and parent is not None:
            OU.objects.create(code=code, name_so=so, name_en=en, level="unit", parent=parent,
                              unit_type=UnitType.objects.get(code="KOOX"))
    _ensure_section_types(UnitType, types, out, dry_run)
    for horin_code, *_ in HORINS:
        for suffix, tcode, so, en in SECTIONS:
            scode = f"{horin_code}-{suffix}"
            if OU.objects.filter(code=scode).exists():
                continue
            out.append(("create_unit", scode))
            parent = OU.objects.filter(code=horin_code).first()
            if not dry_run and parent is not None:
                OU.objects.create(code=scode, name_so=so, name_en=en, level="unit", parent=parent, unit_type=types[tcode])
    old = types.get(OLD_HORIN_TYPE)
    if old is not None:
        stale = OU.objects.filter(unit_type=old)
        for u in stale:
            out.append(("retype_unit", f"{u.code}: {OLD_HORIN_TYPE} -> {HORIN_TYPE}"))
        if not dry_run and HORIN_TYPE in types:
            stale.update(unit_type=types[HORIN_TYPE])

    for code, role, so, en, utype in APPOINTMENTS:
        existing = AppointmentType.objects.filter(code=code).first()
        if existing is not None and code in ("TALIYE_PPG", "KU_XIGEEN_PPG") and existing.unit_type_id \
                and existing.unit_type.code == "PPG_CITY":
            from apps.personnel.models import CommandAppointment  # an intermediate build tied these offices to the city level
            if not CommandAppointment.objects.filter(appointment_type=existing).exists():
                out.append(("retarget_appointment_type", f"{code}: PPG_CITY -> PPG_COMMAND"))
                if not dry_run:
                    AppointmentType.objects.filter(pk=existing.pk).update(unit_type=types["PPG_COMMAND"])
        if existing is None:
            out.append(("create_appointment_type", code))
            if not dry_run:
                AppointmentType.objects.create(code=code, role=role, name_so=so, name_en=en, exclusive=True,
                                               unit_type=types.get(utype))
    return out


def add_city(OU, UnitType, code, name_so, name_en, dry_run=True):
    """Add another city's Guard with the same pattern as Garowe: a city unit, an escort Horin and a reserve Horin, one Koox
    in each. `code` is a short upper-case key (e.g. "BOSASO" gives PPG-BOSASO, PPG-BOSASO-HORIN-ESCORT, ...). Idempotent.
    Creates no people. The Guard commander and deputy (command level) lead every city; each Horin has its own leaders."""
    cmd = OU.objects.filter(code=PPG_COMMAND_CODE).first()
    types = {t.code: t for t in UnitType.objects.filter(code__in=["PPG_CITY", HORIN_TYPE, "KOOX"])}
    if cmd is None or len(types) < 3:
        return [("blocked", "Run apply_ppg_structure --apply first.")]
    out = []
    _ensure_section_types(UnitType, types, out, dry_run)
    city_code = f"PPG-{code}"
    spec = [(city_code, name_so, name_en, cmd, "PPG_CITY")]
    for kind, so, en in (("ESCORT", "Horinka la socda Madaxweynaha", "Horin accompanying the President"),
                         ("RESERVE", "Horinka Kayd", "Reserve Horin")):
        spec.append((f"{city_code}-HORIN-{kind}", f"{so} ({name_so})", f"{en} ({name_en})", city_code, HORIN_TYPE))
        spec.append((f"{city_code}-HORIN-{kind}-K1", "Koox Firfircoon" if kind == "ESCORT" else "Koox Kayd",
                     ("Active Koox" if kind == "ESCORT" else "Reserve Koox") + f" ({name_en})", f"{city_code}-HORIN-{kind}", "KOOX"))
    for kind in ("ESCORT", "RESERVE"):
        for suffix, tcode, so, en in SECTIONS:
            spec.append((f"{city_code}-HORIN-{kind}-{suffix}", so, en, f"{city_code}-HORIN-{kind}", tcode))
    for ucode, so, en, parent, utype in spec:
        if OU.objects.filter(code=ucode).exists():
            continue
        out.append(("create_unit", ucode))
        if not dry_run:
            parent_unit = parent if not isinstance(parent, str) else OU.objects.get(code=parent)
            OU.objects.create(code=ucode, name_so=so, name_en=en, level="unit", parent=parent_unit, unit_type=types[utype])
    return out
