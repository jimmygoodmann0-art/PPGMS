"""Presidential Guard Horin tools: readiness, leadership gaps, and moving people between Horin (reserve activation).

Everything here reads or writes the existing tables only. Reads honour the caller's scope (they are given an already scoped
personnel queryset); moves go through the same validation, version check, history and audit trail as the ordinary Transfer."""
import uuid
from datetime import date

from django.db import transaction
from django.db.models import Q

from apps.accounts import scope
from apps.audit.services import record
from apps.core.concurrency import versioned_update
from apps.organization.models import OrganizationalUnit

from . import services as svc
from .models import CommandAppointment, Personnel

MAX_MOVE = 50


def guard_horins():
    """(Guard command unit, active Horin units below it). Other units of the Horin type elsewhere are never included."""
    cmd = OrganizationalUnit.objects.filter(code="PPG").first()
    if cmd is None:
        return None, OrganizationalUnit.objects.none()
    horins = OrganizationalUnit.objects.filter(unit_type__code="HORIN", active=True, path__startswith=cmd.path)
    return cmd, horins.select_related("parent").order_by("code")


def _open_offices(unit, today):
    rows = CommandAppointment.objects.filter(org_unit=unit, ended_at__isnull=True, effective_from__lte=today).filter(
        Q(effective_to__isnull=True) | Q(effective_to__gte=today)).select_related("personnel__rank", "appointment_type")
    return {r.appointment_type.role: r for r in rows if r.appointment_type.role in ("commander", "deputy")}


def _office(row):
    if row is None:
        return {"filled": False, "person": None}
    p = row.personnel
    return {"filled": True, "person": {"id": str(p.pk), "full_name": p.full_name, "service_number": p.service_number,
                                       "rank": {"code": p.rank.code, "name_en": p.rank.name_en, "name_so": p.rank.name_so}}}


def overview(user, people, today=None):
    """Per Horin: strength, readiness today, leadership offices and rank-order gaps. Leave counts appear only for readers
    who may see leave for that unit; nobody gets medical detail from this view."""
    from apps.leave.models import LeaveRequest

    today = today or date.today()
    cmd, horins = guard_horins()
    serving = people.exclude(status__in=svc.NOT_SERVING).select_related("rank")
    out = {"command": None, "horin": []}
    if cmd is not None:
        offices = _open_offices(cmd, today)
        out["command"] = {"code": cmd.code, "name_en": cmd.name_en, "name_so": cmd.name_so,
                          "commander": _office(offices.get("commander")), "deputy": _office(offices.get("deputy"))}
    for unit in horins:
        members = list(serving.filter(org_unit__path__startswith=unit.path))
        by_status = {}
        for m in members:
            by_status[m.status] = by_status.get(m.status, 0) + 1
        leave_known = scope.can(user, "leave.view", unit=unit)
        on_leave_today = set()
        if leave_known and members:
            on_leave_today = set(LeaveRequest.objects.filter(
                personnel__in=[m.pk for m in members], status="approved", start_date__lte=today, end_date__gte=today
            ).values_list("personnel_id", flat=True))
        active = [m for m in members if m.status == Personnel.Status.ACTIVE]
        available = [m for m in active if m.pk not in on_leave_today]
        offices = _open_offices(unit, today)
        gaps = []
        if "commander" not in offices:
            gaps.append("commander_vacant")
        if "deputy" not in offices:
            gaps.append("deputy_vacant")
        leader_ids = {r.personnel_id for r in offices.values()}
        not_senior = []
        for role in ("commander", "deputy"):
            row = offices.get(role)
            if row is None:
                continue
            lead = row.personnel.rank
            below = [m for m in members if m.pk not in leader_ids and m.rank.active and lead.active
                     and m.rank.sort_order >= lead.sort_order]
            if below:
                gaps.append(f"{role}_not_senior_to_members")
                not_senior += [{"id": str(m.pk), "full_name": m.full_name, "role": role} for m in below[:20]]
        if "commander" in offices and "deputy" in offices \
                and offices["deputy"].personnel.rank.sort_order > offices["commander"].personnel.rank.sort_order:
            gaps.append("deputy_outranks_commander")
        out["horin"].append({
            "unit": {"id": str(unit.pk), "code": unit.code, "name_en": unit.name_en, "name_so": unit.name_so},
            "city": {"code": unit.parent.code, "name_en": unit.parent.name_en, "name_so": unit.parent.name_so},
            "strength": len(members), "by_status": by_status,
            "available_today": len(available) if leave_known else None,   # None = this reader may not see leave
            "on_approved_leave_today": len([m for m in active if m.pk in on_leave_today]) if leave_known else None,
            "commander": _office(offices.get("commander")), "deputy": _office(offices.get("deputy")),
            "gaps": gaps, "not_senior": not_senior})
    return out


def move_between_horin(request, people_qs, ids, target_id, reason, effective_date=None):
    """Move serving people to another Guard Horin (for example reserve -> escort, or back). All or nothing: if any person fails a
    check nothing changes. Same checks, history and audit as the ordinary Transfer, plus one summary audit event.
    Returns (moved_people, errors); errors is {person_id: {field: [codes]}} when the move was refused."""
    from rest_framework.exceptions import ValidationError

    from .serializers import TransferSerializer

    def _uuid(v):
        try:
            return uuid.UUID(str(v))
        except (ValueError, AttributeError, TypeError):
            return None

    _, horins = guard_horins()
    target = horins.filter(pk=_uuid(target_id)).first() if _uuid(target_id) else None
    if target is None:
        return [], {"org_unit": ["not_a_guard_horin"]}
    if not reason or not reason.strip():
        return [], {"reason": ["required"]}
    if not isinstance(ids, list):
        return [], {"personnel": ["must_be_a_list"]}
    ids = list(dict.fromkeys(str(i) for i in ids))
    if not ids or len(ids) > MAX_MOVE:
        return [], {"personnel": ["between_1_and_%d" % MAX_MOVE]}
    if any(_uuid(i) is None for i in ids):
        return [], {"personnel": ["invalid_id"]}
    horin_paths = [h.path for h in horins]
    day = effective_date or date.today()
    people = {str(p.pk): p for p in people_qs.filter(pk__in=ids).select_related("org_unit", "rank")}
    errors = {}
    for pid in ids:
        p = people.get(str(pid))
        if p is None:
            errors[str(pid)] = {"personnel": ["not_found"]}
            continue
        if p.status in svc.NOT_SERVING or p.status == Personnel.Status.DIED:
            errors[str(pid)] = {"status": ["not_serving"]}
            continue
        if not any(p.org_unit.path.startswith(h) for h in horin_paths):
            errors[str(pid)] = {"org_unit": ["not_currently_in_a_guard_horin"]}
            continue
        if CommandAppointment.objects.filter(personnel=p, ended_at__isnull=True).exists():
            errors[str(pid)] = {"personnel": ["holds_an_office_end_it_first"]}  # offices belong to the unit they were made in
            continue
        if not scope.can(request.user, "personnel.manage", unit=p.org_unit):
            errors[str(pid)] = {"org_unit": ["out_of_scope"]}
            continue
        ser = TransferSerializer(p, data={"org_unit": str(target.pk), "reason": reason.strip()[:300],
                                          "effective_date": day.isoformat()}, context={"request": request})
        try:
            ser.is_valid(raise_exception=True)
        except ValidationError as exc:
            errors[str(pid)] = exc.detail if isinstance(exc.detail, dict) else {"error": [str(exc.detail)]}
    if errors:
        return [], errors
    moved = []
    with transaction.atomic():
        for pid in ids:
            p = people[str(pid)]
            old_unit = p.org_unit
            updated = versioned_update(p, {"org_unit": target, "branch": target.branch}, p.version)
            svc.add_history(updated, "org_unit", str(old_unit.pk), str(target.pk), old_unit.name_en, target.name_en,
                            day, reason.strip()[:300], request.user)
            record("personnel.transfer", request=request, entity_type="personnel", entity_id=updated.pk,
                   metadata={"from": str(old_unit.pk), "to": str(target.pk), "effective_date": day.isoformat(), "via": "horin_move"})
            moved.append(updated)
        record("personnel.horin_move", request=request, entity_type="organization", entity_id=target.pk,
               metadata={"count": len(moved), "to": target.code, "reason": reason.strip()[:300]})
    return moved, {}
