"""The police departments left over from the earlier system are hidden, but never one that is in use. Synthetic data only."""
from importlib import import_module

from django.apps import apps

from apps.organization.models import Department, UnitDepartment
from apps.personnel.models import Personnel
from apps.personnel.tests.test_personnel import PersonnelBase

migration = import_module("apps.organization.migrations.0018_retire_unused_police_departments")
CODES = set(migration.POLICE_DEPARTMENTS)


class RetirePoliceDepartmentsTests(PersonnelBase):
    def setUp(self):
        super().setUp()
        Department.objects.filter(code__in=CODES).update(active=True)  # as on a database from before this migration

    def run_migration(self):
        migration.retire_unused(apps, None)
        return set(Department.objects.filter(code__in=CODES, active=True).values_list("code", flat=True))

    def dept(self, code):
        return Department.objects.get(code=code)

    def test_unused_ones_are_hidden_not_deleted_and_operations_stays(self):
        self.assertEqual(self.run_migration(), set())
        self.assertEqual(Department.objects.filter(code__in=CODES).count(), 3)
        self.assertTrue(self.dept("OPERATIONS").active)
        reader = self.client_for(self.make_user("dep_reader", "hq_admin"))
        listed = {d["code"] for d in reader.get("/api/v1/organization/departments/").data}
        self.assertFalse(listed & CODES)
        self.assertIn("OPERATIONS", listed)

    def test_one_with_a_person_or_a_unit_is_kept(self):
        person = self.person("BARI-PPG-A", "Someone In Custody Office")
        Personnel.objects.filter(pk=person.pk).update(department=self.dept("CUSTODY"))
        UnitDepartment.objects.create(unit=self.unit("BARI-PPG-A"), department=self.dept("INVESTIGATION"))
        self.assertEqual(self.run_migration(), {"CUSTODY", "INVESTIGATION"})

    def test_a_renamed_one_is_kept(self):
        Department.objects.filter(code="COMMUNITY").update(name_en="Community Relations")
        self.assertEqual(self.run_migration(), {"COMMUNITY"})
