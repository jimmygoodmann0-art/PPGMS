"""Every role has at least one synthetic sample account, so each can be tried out. Synthetic data only."""
from apps.accounts.management.commands.seed_sample_data import SAMPLE_USERS
from apps.accounts.models import Role
from apps.core.testing import BaseApiTest


class SampleCoverageTests(BaseApiTest):
    def test_every_role_has_a_sample_account(self):
        with_user = {spec[1] for spec in SAMPLE_USERS.values()}
        # The Horin leader has none on purpose: that role records attendance for a real Horin, so its accounts are made by hand.
        missing = set(Role.objects.values_list("code", flat=True)) - with_user - {"horin_leader"}
        self.assertEqual(missing, set())
