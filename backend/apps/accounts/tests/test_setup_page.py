import os
from unittest import mock

from rest_framework.test import APIClient

from apps.accounts.models import RoleAssignment, User
from apps.audit.models import AuditEvent
from apps.core.testing import PASSWORD, BaseApiTest

TOKEN = "setup-token-0123456789abcdef"
URL = "/api/v1/setup/admin/"
STATUS = "/api/v1/setup/status/"
BODY = {"token": TOKEN, "username": "firstadmin", "full_name": "First Admin", "password": PASSWORD}


class SetupPageTests(BaseApiTest):
    def test_disabled_without_a_token(self):
        with mock.patch.dict(os.environ, {"PPGMS_SETUP_TOKEN": ""}):
            self.assertEqual(APIClient().get(STATUS).data["state"], "disabled")
            self.assertEqual(APIClient().post(URL, BODY, format="json").status_code, 404)
        self.assertFalse(User.objects.filter(username="firstadmin").exists())

    def test_short_token_counts_as_disabled(self):
        with mock.patch.dict(os.environ, {"PPGMS_SETUP_TOKEN": "short"}):
            self.assertEqual(APIClient().get(STATUS).data["state"], "disabled")

    def test_creates_a_super_admin_then_closes(self):
        with mock.patch.dict(os.environ, {"PPGMS_SETUP_TOKEN": TOKEN}):
            self.assertEqual(APIClient().get(STATUS).data["state"], "open")
            r = APIClient().post(URL, BODY, format="json")
            self.assertEqual(r.status_code, 201, r.data)
            user = User.objects.get(username="firstadmin")
            self.assertTrue(user.check_password(PASSWORD))
            self.assertTrue(RoleAssignment.objects.filter(user=user, role__code="super_admin").exists())
            self.assertTrue(AuditEvent.objects.filter(action="setup.admin_create", outcome="success").exists())
            # closed for good once an administrator exists
            self.assertEqual(APIClient().get(STATUS).data["state"], "closed")
            again = dict(BODY, username="secondadmin")
            self.assertEqual(APIClient().post(URL, again, format="json").status_code, 404)
            self.assertFalse(User.objects.filter(username="secondadmin").exists())

    def test_wrong_token_is_refused_and_audited(self):
        with mock.patch.dict(os.environ, {"PPGMS_SETUP_TOKEN": TOKEN}):
            r = APIClient().post(URL, dict(BODY, token="not-the-right-token-xxxxx"), format="json")
        self.assertEqual(r.status_code, 403)
        self.assertEqual(r.data["code"], "invalid_setup_token")
        self.assertFalse(User.objects.filter(username="firstadmin").exists())
        self.assertTrue(AuditEvent.objects.filter(action="setup.admin_create", outcome="denied").exists())

    def test_weak_password_and_bad_username_are_refused(self):
        with mock.patch.dict(os.environ, {"PPGMS_SETUP_TOKEN": TOKEN}):
            weak = APIClient().post(URL, dict(BODY, password="password123"), format="json")
            self.assertEqual(weak.status_code, 400)
            self.assertEqual(weak.data["code"], "weak_password")
            bad = APIClient().post(URL, dict(BODY, username="A B"), format="json")
            self.assertEqual(bad.status_code, 400)
            self.assertEqual(bad.data["code"], "invalid_username")
        self.assertFalse(User.objects.filter(username="firstadmin").exists())

    def test_closed_when_an_admin_already_exists(self):
        self.make_user("existing", "super_admin")
        with mock.patch.dict(os.environ, {"PPGMS_SETUP_TOKEN": TOKEN}):
            self.assertEqual(APIClient().get(STATUS).data["state"], "closed")
            self.assertEqual(APIClient().post(URL, BODY, format="json").status_code, 404)
