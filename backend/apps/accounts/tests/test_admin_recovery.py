import os
from io import StringIO
from unittest import mock

from django.core.management import call_command
from django.utils import timezone

from apps.accounts.models import User
from apps.core.testing import PASSWORD, BaseApiTest

NEW = "Fresh-Orchid-Lantern-47"


class AdminRecoveryTests(BaseApiTest):
    def run_cmd(self, **env):
        out = StringIO()
        with mock.patch.dict(os.environ, env):
            call_command("admin_recovery", stdout=out)
        return out.getvalue()

    def test_lists_admins_without_changing_anything(self):
        self.make_user("boss", "super_admin")
        out = self.run_cmd(PPGMS_RESET_USERNAME="", PPGMS_ADMIN_PASSWORD="")
        self.assertIn("username='boss'", out)
        self.assertTrue(User.objects.get(username="boss").check_password(PASSWORD))

    def test_resets_password_and_unlocks(self):
        u = self.make_user("boss", "super_admin")
        User.objects.filter(pk=u.pk).update(failed_login_count=5, locked_until=timezone.now() + timezone.timedelta(minutes=10))
        out = self.run_cmd(PPGMS_RESET_USERNAME="Boss", PPGMS_ADMIN_PASSWORD=NEW)
        self.assertIn("Password reset", out)
        u.refresh_from_db()
        self.assertTrue(u.check_password(NEW))
        self.assertIsNone(u.locked_until)
        self.assertEqual(u.failed_login_count, 0)

    def test_creates_missing_account_as_super_admin(self):
        out = self.run_cmd(PPGMS_RESET_USERNAME="newboss", PPGMS_ADMIN_PASSWORD=NEW)
        self.assertIn("Created super administrator", out)
        self.assertTrue(User.objects.get(username="newboss").assignments.filter(role__code="super_admin").exists())

    def test_weak_password_changes_nothing(self):
        self.make_user("boss", "super_admin")
        out = self.run_cmd(PPGMS_RESET_USERNAME="boss", PPGMS_ADMIN_PASSWORD="short1")
        self.assertIn("weak password", out)
        self.assertTrue(User.objects.get(username="boss").check_password(PASSWORD))
