"""Official Puntland Guard rank catalogue (Addendum to 1.3, version 1.3.1).

The first 16 names and their order were supplied by the institution and are stored exactly as supplied. They are stored
in the database (table `ranks`), so authorised administrators can edit them without touching code; this module is only
the initial content. No translations are invented: the supplied name is used for both language fields until the
institution supplies verified wording. The bracketed "(General)" and "(Marshall)" are part of the supplied names.
"""
import re

OFFICIAL_PPG_RANKS = [
    "Dable", "Alifle", "2 Alifle", "Saddex Alifle", "Isbatoore", "Laba Xarigle", "Saddex Xarigle", "Xidigle",
    "Laba Xidigle", "Captain", "Gaashanle", "Gaashanle dhexe", "Gaashanle sare", "Sarreye Guuto (General)",
    "Sarreye Gaas", "Sarreye Guud (Marshall)",
    "Commander of the Puntland Defense Forces",  # senior military command appointment
    "President / Commander-in-Chief",  # highest constitutional authority
]
CODE_PREFIX = "PA-"  # internal identifier (Puntland Guard, position in the order); editable, not an official code
PROVISIONAL_CODE = re.compile(r"^[EWO]-\d{1,2}$")  # the provisional US-style codes seeded in 1.0-1.3


def code_for(position):
    return f"{CODE_PREFIX}{position:02d}"


def apply_official_ranks(Rank, Personnel, guard, now):
    """Idempotent. Adds the 18 ranks (approved, because supplied as official) and retires the provisional ones.

    Provisional US-style ranks that nobody holds are removed; ones that people hold are kept but deactivated, so no
    personnel record is orphaned or silently re-ranked. Returns (created, removed, deactivated).
    """
    created = removed = deactivated = 0
    for position, name in enumerate(OFFICIAL_PPG_RANKS, start=1):
        rank, was_created = Rank.objects.get_or_create(
            branch=guard, code=code_for(position),
            defaults={"category": "unspecified", "name_en": name, "name_so": name, "sort_order": position,
                      "approval_status": "approved", "approved_at": now, "active": True})
        created += was_created
    for old in Rank.objects.filter(branch=guard):
        if not PROVISIONAL_CODE.match(old.code):
            continue
        if Personnel.objects.filter(rank=old).exists():
            if old.active:
                Rank.objects.filter(pk=old.pk).update(active=False, sort_order=1000 + old.sort_order)
                deactivated += 1
        elif old.approval_status == "draft":
            old.delete()
            removed += 1
        elif old.active:
            Rank.objects.filter(pk=old.pk).update(active=False, sort_order=1000 + old.sort_order)
            deactivated += 1
    return created, removed, deactivated


# --------------------------------------------------------------------------------------------------------------------
# Puntland Presidential Guard (Ciidanka Madaxtooyada Puntland) rank list.
#
# Source: the 14-rank table in the project brief ("Somali rank names and corresponding English equivalents"). Order is
# lowest to highest, and `sort_order` follows it (HIGHER = MORE SENIOR, as everywhere else in the system), so promotion
# records, filters, listings and rank comparisons all use the one stored order. Somali names are the primary labels
# (`name_so`); `name_en` holds the English equivalent. The rows live in the `ranks` table and stay editable there.
#
# The internal service-branch key stays "PPG" for backward compatibility (foreign keys, unit codes, permissions); it
# is a technical key only. Its display names are set to the Presidential Guard by `apply_ppg_identity`.
#
# Rank class (enlisted / warrant / officer) is taken from the English equivalents in the table (Warrant Officer 1 and 2
# are warrant ranks; Lieutenant upward are officer ranks). It is informational and editable.
# --------------------------------------------------------------------------------------------------------------------
PPG_CODE_PREFIX = "PPG-"
LEGACY_CODE_PREFIX = CODE_PREFIX  # "PA-": the 18-rank Guard list that this catalogue replaces
# position, Somali, abbreviation, English equivalent, category
PPG_RANKS = [
    (1, "Alifle", "", "Lance Corporal", "enlisted"),
    (2, "Laba Alifle", "", "Corporal", "enlisted"),
    (3, "Sadex Alifle", "", "Sergeant", "enlisted"),
    (4, "Xadhigle", "", "Warrant Officer 1", "warrant"),
    (5, "Lada Xadhigle", "", "Warrant Officer 2", "warrant"),
    (6, "Xidigle", "", "Lieutenant", "officer"),
    (7, "Laba Xidigle", "", "First Lieutenant", "officer"),
    (8, "Sadex Xidigle", "", "Captain", "officer"),
    (9, "Gaashaanle", "", "Major", "officer"),
    (10, "Gaashaanle Dhexe", "G. Dhexe", "Lieutenant Colonel", "officer"),
    (11, "Gaashaanle Sare", "G. Sare", "Colonel", "officer"),
    (12, "Sarreeye Guuto", "", "Brigadier General", "officer"),
    (13, "Sarreeye Gaas", "", "Major General", "officer"),
    (14, "Sarreeye Guud", "", "Lieutenant General", "officer"),
]


def ppg_code_for(position):
    return f"{PPG_CODE_PREFIX}{position:02d}"


def apply_ppg_ranks(Rank, Personnel, branch, now):
    """Idempotent. Adds the 14 Presidential Guard ranks (approved, because supplied as the official list) and retires the
    legacy 18-rank Guard list WITHOUT touching anyone's record.

    Legacy ranks are never deleted and never re-mapped automatically: people who hold one keep it (inactive, parked at
    sort_order >= 1000 so it can never look senior) until an authorised user moves them with the normal change-rank
    action. No mapping from the old list to the new one was supplied, and several names differ (for example "Dable",
    "Isbatoore"), so guessing would silently change someone's rank. Returns (created, retired)."""
    created = retired = 0
    for position, so, abbr, en, category in PPG_RANKS:
        rank, was_created = Rank.objects.get_or_create(
            branch=branch, code=ppg_code_for(position),
            defaults={"category": category, "name_so": so, "name_en": en, "abbreviation": abbr, "sort_order": position,
                      "approval_status": "approved", "approved_at": now, "active": True})
        created += was_created
    for old in Rank.objects.filter(branch=branch, code__startswith=LEGACY_CODE_PREFIX, active=True):
        Rank.objects.filter(pk=old.pk).update(
            active=False, sort_order=old.sort_order + 1000 if old.sort_order < 1000 else old.sort_order)
        retired += 1
    return created, retired


def restore_legacy_ranks(Rank, branch):
    """Rollback helper for migration 0008: reactivates the legacy list and retires (never deletes) the PPG list."""
    restored = 0
    for old in Rank.objects.filter(branch=branch, code__startswith=LEGACY_CODE_PREFIX, active=False, sort_order__gte=1000):
        Rank.objects.filter(pk=old.pk).update(active=True, sort_order=old.sort_order - 1000)
        restored += 1
    Rank.objects.filter(branch=branch, code__startswith=PPG_CODE_PREFIX).update(active=False)
    return restored
