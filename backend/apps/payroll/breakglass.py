"""Super administrator override of the "must be a different person" rules in payroll, payments and death confirmation.

A user holding `system.full_access` (super_admin) passes these checks: the super administrator may approve, verify, authorise and
confirm their own work. Nothing else is overridden: state, amounts, evidence and permissions still apply, and no other role is
affected. Every use is written to the audit log as `breakglass.override` with the check that was skipped (and a reason, if one was sent
in the optional X-Override-Reason header). Switch the override off completely with ARMYHQ_BREAK_GLASS=0.
"""
from contextvars import ContextVar

from django.conf import settings

from apps.audit.services import record

_reason = ContextVar("override_reason", default="")


class BreakGlassMiddleware:
    """Make this request's optional note (X-Override-Reason) visible to the service layer, and clear it afterwards."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        token = _reason.set(" ".join(str(request.META.get("HTTP_X_OVERRIDE_REASON", "")).split())[:300])
        try:
            return self.get_response(request)
        finally:
            _reason.reset(token)


def bypass(user, check, entity_type, entity_id):
    """True when this user may skip the named different-person check. Audits every use."""
    from apps.accounts.scope import FULL_ACCESS, permission_codes
    if not getattr(settings, "BREAK_GLASS_ENABLED", True):
        return False
    if FULL_ACCESS not in permission_codes(user):
        return False
    record("breakglass.override", actor=user, entity_type=entity_type, entity_id=entity_id,
           metadata={"check": check, "reason": _reason.get() or "super administrator"})
    return True
