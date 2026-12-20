import os

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.accounts.models import Role, RoleAssignment, User
from apps.accounts.serializers import check_password_strength
from apps.accounts.services import USERNAME_PATTERN, revoke_user_sessions
from apps.audit.services import record
from apps.organization.models import OrganizationalUnit


class Command(BaseCommand):
    help = (
        "Start-up recovery for a server with no shell. Always lists the administrator accounts (usernames only). "
        "When PPGMS_RESET_USERNAME and PPGMS_ADMIN_PASSWORD are both set, it sets that account's password and unlocks it, "
        "or creates it as a super administrator if it does not exist. Remove both variables afterwards."
    )

    def handle(self, *args, **opts):
        self._list_admins()
        username = os.environ.get("PPGMS_RESET_USERNAME", "").strip().lower()
        password = os.environ.get("PPGMS_ADMIN_PASSWORD", "")
        if not username:
            return
        if not password:
            self.stdout.write("PPGMS_RESET_USERNAME is set but PPGMS_ADMIN_PASSWORD is empty: nothing changed.")
            return
        if not USERNAME_PATTERN.match(username):
            self.stdout.write(self.style.ERROR(
                f"Recovery skipped: '{username}' is not a valid username (3-64 characters: lowercase letters, digits, . _ -)."))
            return
        try:
            check_password_strength(password)
        except Exception as exc:
            detail = getattr(exc, "detail", None)
            msgs = [str(m) for m in detail] if isinstance(detail, list) else [str(exc)]
            self.stdout.write(self.style.ERROR(f"Recovery skipped: weak password. {' '.join(msgs)}"))
            return
        with transaction.atomic():
            user = User.objects.filter(username=username).first()
            if user is not None:
                user.set_password(password)
                user.is_active = True
                user.must_change_password = False
                user.failed_login_count = 0
                user.locked_until = None
                user.save()
                revoke_user_sessions(user)
                record("user.admin_recovery", actor=None, entity_type="user", entity_id=user.pk,
                       metadata={"via": "startup_recovery", "action": "password_reset"})
                self.stdout.write(self.style.SUCCESS(f"Password reset and account unlocked for '{username}'."))
                return
            hq = OrganizationalUnit.objects.filter(level="headquarters").first()
            role = Role.objects.filter(code="super_admin").first()
            if not hq or not role:
                self.stdout.write(self.style.ERROR("Recovery skipped: reference data is not loaded yet."))
                return
            user = User.objects.create_user(username, password=password, full_name=username, must_change_password=False)
            RoleAssignment.objects.create(user=user, role=role, org_unit=hq)
            record("user.admin_recovery", actor=None, entity_type="user", entity_id=user.pk,
                   metadata={"via": "startup_recovery", "action": "created"})
            self.stdout.write(self.style.SUCCESS(f"Created super administrator '{username}'."))

    def _list_admins(self):
        rows = (RoleAssignment.objects.filter(role__code__in=("super_admin", "hq_admin"), revoked_at__isnull=True)
                .select_related("user", "role").order_by("user__username"))
        if not rows:
            self.stdout.write("Administrator accounts: none.")
            return
        for ra in rows:
            u = ra.user
            self.stdout.write(f"Administrator account: username='{u.username}' role={ra.role.code} active={u.is_active} "
                              f"locked={bool(u.locked_until)} failed_logins={u.failed_login_count} mfa={u.mfa_enabled}")
