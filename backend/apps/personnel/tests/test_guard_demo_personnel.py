from collections import Counter
from unittest import mock

from django.core.management import call_command

from apps.core.testing import BaseApiTest
from apps.organization.models import OrganizationalUnit as OU, UnitDepartment
from apps.personnel.models import Personnel


class GuardDemoPersonnelTests(BaseApiTest):
    def make(self, n=120):
        # the test database also has the legacy regional commands; the Guard has none, so ignore them here
        with mock.patch("apps.personnel.management.commands.seed_test_personnel._units", return_value=[]):
            call_command("seed_test_personnel", "--count", str(n), verbosity=0)
        return Personnel.objects.filter(service_number__startswith="TST-")

    def test_every_guard_unit_gets_people(self):
        people = self.make()
        self.assertEqual(people.count(), 120)
        units = set(OU.objects.filter(branch__code="PPG", level__in=["branch_command", "unit"]).values_list("pk", flat=True))
        self.assertEqual(set(people.values_list("org_unit_id", flat=True)), units)

    def test_departments_are_assigned_and_established_in_the_unit(self):
        people = self.make()
        with_dept = people.exclude(department__isnull=True)
        self.assertGreater(with_dept.count(), 50)
        for p in with_dept:
            self.assertTrue(UnitDepartment.objects.filter(unit=p.org_unit, department=p.department, active=True).exists())
        codes = Counter(with_dept.values_list("department__code", flat=True))
        for code in ("MEDICAL", "FINANCE", "LOGISTICS", "OPERATIONS", "COMMAND_ADMIN"):
            self.assertIn(code, codes)

    def test_reporting_lines_and_no_top_two_ranks(self):
        people = self.make()
        self.assertGreater(people.exclude(supervisor__isnull=True).count(), 90)
        top2 = set(__import__("apps.ranks.models", fromlist=["Rank"]).Rank.objects.filter(branch__code="PPG").order_by("-sort_order").values_list("pk", flat=True)[:2])
        self.assertFalse(people.filter(rank_id__in=top2).exists())

    def test_rerun_is_idempotent_and_delete_clears(self):
        self.make(60)
        first = Counter(Personnel.objects.filter(service_number__startswith="TST-").values_list("org_unit__code", flat=True))
        self.make(60)
        self.assertEqual(first, Counter(Personnel.objects.filter(service_number__startswith="TST-").values_list("org_unit__code", flat=True)))
        call_command("seed_test_personnel", "--delete", verbosity=0)
        self.assertFalse(Personnel.objects.filter(service_number__startswith="TST-").exists())
