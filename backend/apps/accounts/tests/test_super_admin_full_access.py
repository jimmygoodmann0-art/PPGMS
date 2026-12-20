"""Guard rails for the rule "nothing in the system is hidden from the super administrator".

The super administrator's role is every permission in the catalogue (re-synced by `seed_reference_data` on each deploy), plus
`system.full_access`, which lifts the restricted-unit gate and module switches and allows own-work approval. These tests fail the
build if a future change would quietly put something out of the super administrator's reach: a permission that exists but is not
granted to the role, or code that checks for a permission that is not in the catalogue (so no role could ever hold it).
Deliberate integrity controls are NOT access gaps and stay: the append-only audit log, append-only records and MFA.
The payroll "different person" rules are overridden for the super administrator (audited), see payroll/breakglass.py.
"""
import re
from pathlib import Path

from django.conf import settings
from django.test import override_settings
from django.urls import get_resolver
from rest_framework.request import Request
from rest_framework.test import APIRequestFactory

from apps.accounts.permissions import ScopedPermission

from apps.accounts import scope
from apps.accounts.models import Role
from apps.core.management.commands.seed_reference_data import PERMISSIONS
from apps.core.testing import BaseApiTest

CHECKS = [
    r'\(\s*"([a-z_]+\.[a-z_]+)"\s*,\s*"(?:any|global|unit)"\s*\)',      # permission_map entries
    r'\bcan\(\s*[\w.]+\s*,\s*"([a-z_]+\.[a-z_]+)"',                       # scope.can(user, "code", ...)
    r'unit_scope_q\(\s*[\w.]+\s*,\s*"([a-z_]+\.[a-z_]+)"',
    r'scoped_units\(\s*[\w.]+\s*,\s*"([a-z_]+\.[a-z_]+)"',
]


def _view_classes():
    found = {}

    def walk(patterns):
        for p in patterns:
            if hasattr(p, "url_patterns"):
                walk(p.url_patterns)
            else:
                cls = getattr(p.callback, "cls", None) or getattr(p.callback, "view_class", None)
                if cls is not None:
                    found[cls] = True
    walk(get_resolver().url_patterns)
    return list(found)


class SuperAdminFullAccessTests(BaseApiTest):
    def test_the_role_holds_every_permission_in_the_catalogue(self):
        held = set(Role.objects.get(code="super_admin").permissions.values_list("code", flat=True))
        self.assertEqual(set(PERMISSIONS) - held, set(), "A catalogue permission is missing from the super administrator role.")
        self.assertIn(scope.FULL_ACCESS, held)

    def test_a_super_administrator_account_holds_them_all_and_sees_restricted_units(self):
        boss = self.make_user("boss", "super_admin")
        self.assertTrue(set(PERMISSIONS) <= scope.permission_codes(boss))
        self.assertTrue(scope.has_full_access(boss))

    def test_no_code_checks_for_a_permission_that_does_not_exist(self):
        """A permission that is checked but not in the catalogue can never be granted to anyone, super administrator included."""
        root = Path(settings.BASE_DIR) / "apps"
        unknown = {}
        for path in root.rglob("*.py"):
            parts = set(path.parts)
            if "tests" in parts or "migrations" in parts or path.name.startswith("seed_"):
                continue
            text = path.read_text(encoding="utf-8")
            for pattern in CHECKS:
                for code in re.findall(pattern, text):
                    if code not in PERMISSIONS:
                        unknown.setdefault(code, set()).add(str(path.relative_to(root)))
        self.assertEqual(unknown, {}, "These permission codes are checked in code but are not in the PERMISSIONS catalogue.")

    def test_the_super_administrator_passes_the_permission_map_of_every_view(self):
        """Every action of every view that declares a permission_map lets the super administrator in (an action missing from a map is
        denied to everyone, so this also catches a forgotten entry)."""
        boss = self.make_user("boss", "super_admin")
        request = Request(APIRequestFactory().get("/"))
        request.user = boss
        refused = []
        for cls in _view_classes():
            pmap = getattr(cls, "permission_map", None)
            classes = [c for c in getattr(cls, "permission_classes", []) if isinstance(c, type)]
            if not pmap or not any(issubclass(c, ScopedPermission) for c in classes):
                continue
            for action in pmap:
                view = cls()
                view.action, view.request, view.allow_restricted = action, request, True
                if not ScopedPermission().has_permission(request, view):
                    refused.append(f"{cls.__name__}.{action}")
        self.assertEqual(refused, [], "The super administrator is refused by these view actions.")

    @override_settings(PERSONNEL_EXPORT_ENABLED=False, REPORT_EXPORT_ENABLED=False, INTEGRATIONS_ENABLED=False)
    def test_module_switches_that_are_off_do_not_hide_features_from_the_super_administrator(self):
        boss = self.client_for(self.make_user("boss", "super_admin")).get("/api/v1/auth/me/").json()["features"]
        self.assertTrue(boss["personnel_export"] and boss["report_export"] and boss["integrations"])
        admin = self.client_for(self.make_user("adm", "hq_admin")).get("/api/v1/auth/me/").json()["features"]
        self.assertFalse(admin["personnel_export"] or admin["report_export"] or admin["integrations"])
