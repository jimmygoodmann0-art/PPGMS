"""Puntland Presidential Guard adaptation: identity, ranks, single-Horin structure, leadership appointments.

Synthetic data only. Nothing here creates personnel or appointments through the seed; tests that need people create them
explicitly and say so."""
from datetime import date

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from apps.audit.models import AuditEvent
from apps.organization import ppg_structure
from apps.organization.models import OrganizationalUnit as OU
from apps.organization.models import ServiceBranch, UnitType
from apps.personnel import services as svc
from apps.personnel.models import AppointmentType, CommandAppointment, Personnel
from apps.personnel.tests.test_personnel import PersonnelBase
from apps.ranks.models import Rank


class PpgSeedTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_reference_data", verbosity=0)  # no --with-test-regions: this is the real deployment seed

    def test_identity(self):
        b = ServiceBranch.objects.get(code="PPG")  # internal key
        self.assertEqual((b.name_en, b.name_so), ("Puntland Presidential Guard", "Ciidanka Madaxtooyada Puntland"))
        cmd = OU.objects.get(code="PPG")
        self.assertEqual((cmd.name_en, cmd.name_so), ("Puntland Presidential Guard", "Ciidanka Madaxtooyada Puntland"))

    def test_structure_is_one_command_and_two_horin_only(self):
        self.assertEqual(set(OU.objects.values_list("code", flat=True)), {"HQ", "PPG", "PPG-GAROWE", "PPG-HORIN-ESCORT", "PPG-HORIN-RESERVE",
                                                                         "PPG-HORIN-ESCORT-K1", "PPG-HORIN-RESERVE-K1"}
                         | {f"PPG-HORIN-{k}-{x}" for k in ("ESCORT", "RESERVE") for x in ("OPS", "ADMIN", "FIN", "SUPPLY", "MED")})
        for code in ("PPG-HORIN-ESCORT", "PPG-HORIN-RESERVE"):
            self.assertEqual(OU.objects.get(code=code).parent.code, "PPG-GAROWE")
        self.assertEqual(OU.objects.get(code="PPG-GAROWE").parent.code, "PPG")
        self.assertFalse(OU.objects.filter(level="region").exists())
        for code, parent in (("PPG-HORIN-ESCORT-K1", "PPG-HORIN-ESCORT"), ("PPG-HORIN-RESERVE-K1", "PPG-HORIN-RESERVE")):
            koox = OU.objects.get(code=code)  # one Koox per Horin, Guard unit type
            self.assertEqual((koox.unit_type.code, koox.parent.code), ("KOOX", parent))
        self.assertEqual(OU.objects.filter(unit_type__code="HORIN").count(), 2)

    def test_single_horin_build_is_renamed_not_duplicated(self):
        OU.objects.filter(parent__code="PPG-HORIN-RESERVE").delete()
        OU.objects.filter(code="PPG-HORIN-RESERVE").delete()
        OU.objects.filter(code="PPG-HORIN-ESCORT").update(code="PPG-HORIN")
        call_command("apply_ppg_structure", "--apply", verbosity=0)
        self.assertEqual(set(OU.objects.filter(unit_type__code="HORIN").values_list("code", flat=True)),
                         {"PPG-HORIN-ESCORT", "PPG-HORIN-RESERVE"})

    def test_both_horin_have_the_same_five_sections_and_all_default_departments_exist(self):
        from apps.organization.models import Department
        for k in ("ESCORT", "RESERVE"):
            got = {u.code.rsplit("-", 1)[1]: u.unit_type.code for u in OU.objects.filter(parent__code=f"PPG-HORIN-{k}", code__regex=r"-(OPS|ADMIN|FIN|SUPPLY|MED)$")}
            self.assertEqual(got, {"OPS": "URUR_HOWLGELIN", "ADMIN": "URUR_XAFIIS", "FIN": "URUR_LACAG", "SUPPLY": "URUR_SAAD",
                                   "MED": "URUR_CAAFIMAAD"})
        self.assertEqual(set(Department.objects.filter(active=True).values_list("code", flat=True)),
                         {"COMMAND_ADMIN", "HR", "MEDICAL", "FINANCE", "LOGISTICS", "COMMUNICATIONS", "TRAINING", "OPERATIONS"})
        # left over from the police version: hidden by organization migration 0018
        self.assertEqual(set(Department.objects.filter(active=False).values_list("code", flat=True)), {"INVESTIGATION", "CUSTODY", "COMMUNITY"})

    def test_leadership_offices_exist_but_nobody_is_appointed(self):
        types = {t.code: t.role for t in AppointmentType.objects.filter(code__in=["TALIYE_PPG", "KU_XIGEEN_PPG"])}
        self.assertEqual(types, {"TALIYE_PPG": "commander", "KU_XIGEEN_PPG": "deputy"})
        self.assertEqual(set(AppointmentType.objects.filter(code__in=["TALIYE_PPG", "KU_XIGEEN_PPG"]).values_list("unit_type__code", flat=True)),
                         {"PPG_COMMAND"})
        self.assertEqual(CommandAppointment.objects.count(), 0)
        self.assertEqual(Personnel.objects.count(), 0)

    def test_each_horin_has_its_own_leader_offices_and_can_hold_koox_and_unug(self):
        types = {t.code: (t.role, t.unit_type.code) for t in AppointmentType.objects.filter(code__in=["TALIYE_HORIN", "KU_XIGEEN_HORIN"])}
        self.assertEqual(types, {"TALIYE_HORIN": ("commander", "HORIN"), "KU_XIGEEN_HORIN": ("deputy", "HORIN")})
        self.assertTrue(AppointmentType.objects.get(code="TALIYE_HORIN").exclusive)  # one commander per Horin at a time
        horin = OU.objects.get(code="PPG-HORIN-ESCORT")
        koox = OU.objects.create(code="PPG-ESCORT-K1", name_en="Test Koox", level="unit", parent=horin,
                                 unit_type=UnitType.objects.get(code="KOOX"))
        unug = OU.objects.create(code="PPG-ESCORT-K1-U1", name_en="Test Unug", level="unit", parent=koox,
                                 unit_type=UnitType.objects.get(code="UNUG"))
        self.assertTrue(unug.path.startswith(horin.path))  # sub-units sit inside their Horin's subtree

    def test_a_horin_built_directly_under_the_command_is_moved_with_its_subtree(self):
        cmd, escort = OU.objects.get(code="PPG"), OU.objects.get(code="PPG-HORIN-ESCORT")
        OU.objects.filter(pk=escort.pk).update(parent=cmd, path=f"{cmd.path}{escort.pk.hex}/")  # simulate the earlier layout
        koox = OU.objects.get(code="PPG-HORIN-ESCORT-K1")
        OU.objects.filter(pk=koox.pk).update(path=f"{cmd.path}{escort.pk.hex}/{koox.pk.hex}/")
        call_command("apply_ppg_structure", "--apply", verbosity=0)
        city = OU.objects.get(code="PPG-GAROWE")
        escort.refresh_from_db(); koox.refresh_from_db()
        self.assertEqual(escort.parent_id, city.pk)
        self.assertEqual(escort.path, f"{city.path}{escort.pk.hex}/")
        self.assertEqual(koox.path, f"{escort.path}{koox.pk.hex}/")

    def test_offices_tied_to_the_city_level_by_an_intermediate_build_move_back_to_the_command(self):
        AppointmentType.objects.filter(code="TALIYE_PPG").update(unit_type=UnitType.objects.get(code="PPG_CITY"))
        call_command("apply_ppg_structure", "--apply", verbosity=0)
        self.assertEqual(AppointmentType.objects.get(code="TALIYE_PPG").unit_type.code, "PPG_COMMAND")

    def test_another_city_gets_the_same_pattern_and_adding_twice_changes_nothing(self):
        args = ("add_ppg_city", "TEST", "--name-so", "Magaalo Tijaabo", "--name-en", "Test City", "--apply")
        call_command(*args, verbosity=0)
        codes = set(OU.objects.filter(code__startswith="PPG-TEST").values_list("code", flat=True))
        self.assertEqual(codes, {"PPG-TEST", "PPG-TEST-HORIN-ESCORT", "PPG-TEST-HORIN-RESERVE",
                                 "PPG-TEST-HORIN-ESCORT-K1", "PPG-TEST-HORIN-RESERVE-K1"}
                         | {f"PPG-TEST-HORIN-{k}-{x}" for k in ("ESCORT", "RESERVE") for x in ("OPS", "ADMIN", "FIN", "SUPPLY", "MED")})
        before = OU.objects.count()
        call_command(*args, verbosity=0)
        self.assertEqual(OU.objects.count(), before)
        self.assertEqual(OU.objects.get(code="PPG-TEST").parent.code, "PPG")

    def test_units_from_the_earlier_ppg_horin_type_are_moved_to_horin(self):
        old = UnitType.objects.create(code="PPG_HORIN", name_en="Horin (earlier build)", name_so="Horin", tier=2)
        OU.objects.filter(code="PPG-HORIN-RESERVE").update(unit_type=old)
        call_command("apply_ppg_structure", "--apply", verbosity=0)
        self.assertEqual(OU.objects.get(code="PPG-HORIN-RESERVE").unit_type.code, "HORIN")

    def test_fourteen_ranks_in_order_with_english_equivalents(self):
        ranks = list(Rank.objects.filter(active=True).order_by("sort_order"))
        self.assertEqual(len(ranks), 14)
        self.assertEqual([r.sort_order for r in ranks], list(range(1, 15)))
        self.assertEqual((ranks[0].name_so, ranks[0].name_en), ("Alifle", "Lance Corporal"))
        self.assertEqual((ranks[10].name_so, ranks[10].name_en, ranks[10].abbreviation), ("Gaashaanle Sare", "Colonel", "G. Sare"))
        self.assertEqual((ranks[13].name_so, ranks[13].name_en), ("Sarreeye Guud", "Lieutenant General"))
        self.assertEqual([r.category for r in ranks[3:5]], ["warrant", "warrant"])

    def test_seeding_twice_creates_no_duplicates(self):
        before = (Rank.objects.count(), OU.objects.count(), AppointmentType.objects.count(), UnitType.objects.count())
        call_command("seed_reference_data", verbosity=0)
        call_command("apply_ppg_structure", "--apply", verbosity=0)
        self.assertEqual(before, (Rank.objects.count(), OU.objects.count(), AppointmentType.objects.count(), UnitType.objects.count()))

    def test_dry_run_writes_nothing_and_a_missing_horin_is_restored(self):
        OU.objects.filter(parent__code="PPG-HORIN-RESERVE").delete()
        OU.objects.filter(code="PPG-HORIN-RESERVE").delete()
        lines = ppg_structure.apply(OU, UnitType, ServiceBranch, AppointmentType, dry_run=True)
        self.assertEqual(lines[:2], [("create_unit", "PPG-HORIN-RESERVE"), ("create_unit", "PPG-HORIN-RESERVE-K1")])
        self.assertEqual(len(lines), 7)  # the Horin, its Koox and its five sections
        self.assertFalse(OU.objects.filter(code="PPG-HORIN-RESERVE").exists())
        call_command("apply_ppg_structure", "--apply", verbosity=0)
        self.assertTrue(OU.objects.filter(code="PPG-HORIN-RESERVE").exists())
        self.assertTrue(AuditEvent.objects.filter(action="org.ppg_structure_applied").exists())

    def test_administrator_edited_branch_name_is_kept(self):
        ServiceBranch.objects.filter(code="PPG").update(name_en="Edited by an administrator")
        call_command("apply_ppg_structure", "--apply", verbosity=0)
        self.assertEqual(ServiceBranch.objects.get(code="PPG").name_en, "Edited by an administrator")


class CommanderDeputyTests(PersonnelBase):
    """Both leaders are Gaashaanle Sare. The deputy may report to the commander only while the two appointments stand."""

    def setUp(self):
        super().setUp()
        self.admin = self.make_user("sa", "super_admin")
        self.horin = self.unit("PPG-HORIN-ESCORT")
        self.cmd_unit = self.unit("PPG")  # the commander and deputy lead the whole Guard (every city)
        self.colonel = self.rank("PPG-11")
        self.commander = svc.create_personnel(None, full_name="Test Commander", phone="", service_number=None,
                                              org_unit=self.horin, rank=self.colonel, status="active", effective_date=None)
        self.deputy = svc.create_personnel(None, full_name="Test Deputy", phone="", service_number=None,
                                           org_unit=self.horin, rank=self.colonel, status="active", effective_date=None)

    def appoint(self, person, code):
        return CommandAppointment.objects.create(personnel=person, org_unit=self.cmd_unit,
                                                 appointment_type=AppointmentType.objects.get(code=code),
                                                 effective_from=date.today())

    def test_both_may_hold_the_same_rank_and_appointments_are_separate_from_rank(self):
        self.appoint(self.commander, "TALIYE_PPG")
        self.appoint(self.deputy, "KU_XIGEEN_PPG")
        self.assertEqual({self.commander.rank.name_en, self.deputy.rank.name_en}, {"Colonel"})
        self.assertEqual(Personnel.objects.get(pk=self.deputy.pk).rank_id, self.colonel.pk)  # appointing never changes rank

    def test_deputy_may_report_to_commander_only_while_both_appointments_stand(self):
        with self.assertRaises(svc.RuleError) as e:  # same rank and no appointments: the normal strict rule applies
            svc.check_supervisor(self.admin, self.deputy, self.commander)
        self.assertEqual(e.exception.code, "supervisor_not_senior")
        a = self.appoint(self.commander, "TALIYE_PPG")
        self.appoint(self.deputy, "KU_XIGEEN_PPG")
        svc.check_supervisor(self.admin, self.deputy, self.commander)  # authorised exception
        with self.assertRaises(svc.RuleError):  # never the other way round
            svc.check_supervisor(self.admin, self.commander, self.deputy)
        CommandAppointment.objects.filter(pk=a.pk).update(ended_at=timezone.now())
        with self.assertRaises(svc.RuleError):
            svc.check_supervisor(self.admin, self.deputy, self.commander)

    def test_the_exception_does_not_extend_to_other_equal_ranks(self):
        peer = svc.create_personnel(None, full_name="Test Peer", phone="", service_number=None, org_unit=self.horin,
                                    rank=self.colonel, status="active", effective_date=None)
        self.appoint(self.commander, "TALIYE_PPG")
        self.appoint(self.deputy, "KU_XIGEEN_PPG")
        with self.assertRaises(svc.RuleError):
            svc.check_supervisor(self.admin, peer, self.commander)

    def test_a_junior_supervisor_is_still_refused_even_for_the_command_pair(self):
        low = svc.create_personnel(None, full_name="Test Junior", phone="", service_number=None, org_unit=self.horin,
                                   rank=self.rank("PPG-03"), status="active", effective_date=None)
        self.appoint(low, "TALIYE_PPG")
        self.appoint(self.deputy, "KU_XIGEEN_PPG")
        with self.assertRaises(svc.RuleError):
            svc.check_supervisor(self.admin, self.deputy, low)


class HorinRosterTests(PersonnelBase):
    """The roster shows the escort and reserve Horin, follows an ordinary transfer, and respects read scope."""

    def test_roster_follows_a_transfer_between_the_two_horin(self):
        admin = self.make_user("sa", "super_admin")
        escort, reserve = self.unit("PPG-HORIN-ESCORT"), self.unit("PPG-HORIN-RESERVE")
        p = svc.create_personnel(None, full_name="Test Member", phone="", service_number=None, org_unit=escort,
                                 rank=self.rank("PPG-03"), status="active", effective_date=None)
        c = self.client_for(admin)

        def where():
            data = c.get("/api/v1/personnel/horin-roster/").data["horin"]
            return {h["unit"]["code"]: [m["full_name"] for m in h["members"]] for h in data}

        self.assertEqual(where(), {"PPG-HORIN-ESCORT": ["Test Member"], "PPG-HORIN-RESERVE": []})
        r = c.post(f"/api/v1/personnel/{p.pk}/transfer/", {"org_unit": str(reserve.pk), "version": p.version}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(where(), {"PPG-HORIN-ESCORT": [], "PPG-HORIN-RESERVE": ["Test Member"]})

    def test_roster_includes_people_in_a_horin_sub_unit(self):
        horin = self.unit("PPG-HORIN-RESERVE")
        koox = OU.objects.create(code="PPG-RES-K1", name_en="Test Koox", level="unit", parent=horin,
                                 unit_type=UnitType.objects.get(code="KOOX"))
        svc.create_personnel(None, full_name="Koox Member", phone="", service_number=None, org_unit=koox,
                             rank=self.rank("PPG-03"), status="active", effective_date=None)
        data = self.client_for(self.make_user("sa", "super_admin")).get("/api/v1/personnel/horin-roster/").data["horin"]
        reserve = next(h for h in data if h["unit"]["code"] == "PPG-HORIN-RESERVE")
        self.assertEqual([m["full_name"] for m in reserve["members"]], ["Koox Member"])

    def test_anonymous_cannot_read_the_roster(self):
        self.assertIn(self.client.get("/api/v1/personnel/horin-roster/").status_code, (401, 403))


class HorinToolsTests(PersonnelBase):
    """Reserve activation (moves between Horin), readiness and leadership gaps. Synthetic people only."""

    def setUp(self):
        super().setUp()
        self.admin = self.make_user("sa", "super_admin")
        self.c = self.client_for(self.admin)
        self.escort, self.reserve = self.unit("PPG-HORIN-ESCORT"), self.unit("PPG-HORIN-RESERVE")

    def person(self, name, unit, rank="PPG-03", status="active"):
        return svc.create_personnel(None, full_name=name, phone="", service_number=None, org_unit=unit,
                                    rank=self.rank(rank), status=status, effective_date=None)

    def overview(self):
        return {h["unit"]["code"]: h for h in self.c.get("/api/v1/personnel/horin-overview/").data["horin"]}

    def move(self, people, target, reason="Test activation"):
        return self.c.post("/api/v1/personnel/horin-move/", {"personnel": [str(p.pk) for p in people],
                                                              "org_unit": str(target.pk), "reason": reason}, format="json")

    def test_activation_moves_people_with_history_and_audit(self):
        a, b = self.person("Res One", self.reserve), self.person("Res Two", self.reserve)
        r = self.move([a, b], self.escort)
        self.assertEqual((r.status_code, r.data["count"]), (200, 2), r.content)
        a.refresh_from_db()
        self.assertEqual(a.org_unit_id, self.escort.pk)
        self.assertTrue(a.history.filter(field="org_unit", reason="Test activation").exists())
        self.assertTrue(AuditEvent.objects.filter(action="personnel.horin_move").exists())
        self.assertEqual(self.overview()["PPG-HORIN-ESCORT"]["strength"], 2)
        back = self.move([a], self.reserve, "Stand down")  # and back again
        self.assertEqual(back.status_code, 200, back.content)

    def test_a_move_is_all_or_nothing_and_needs_a_reason(self):
        ok = self.person("Res Ok", self.reserve)
        gone = self.person("Retired Person", self.reserve, status="retired")
        r = self.move([ok, gone], self.escort)
        self.assertEqual(r.status_code, 400)
        ok.refresh_from_db()
        self.assertEqual(ok.org_unit_id, self.reserve.pk)  # nobody moved
        self.assertEqual(self.move([ok], self.escort, "  ").status_code, 400)

    def test_only_guard_horin_are_valid_targets_and_sources(self):
        p = self.person("Res Three", self.reserve)
        self.assertEqual(self.move([p], self.unit("BARI-PPG-A")).status_code, 400)  # not a Guard Horin
        outsider = svc.create_personnel(None, full_name="Outsider", phone="", service_number=None, org_unit=self.unit("BARI-PPG-A"),
                                        rank=self.rank("PPG-03"), status="active", effective_date=None)
        self.assertEqual(self.move([outsider], self.escort).status_code, 400)  # not currently in a Guard Horin
        self.assertEqual(self.c.post("/api/v1/personnel/horin-move/", {"personnel": ["nope"], "org_unit": "x", "reason": "r"},
                                     format="json").status_code, 400)

    def test_an_office_holder_must_be_released_before_moving(self):
        p = self.person("Horin Commander", self.reserve, rank="PPG-10")
        CommandAppointment.objects.create(personnel=p, org_unit=self.reserve, effective_from=date.today(),
                                          appointment_type=AppointmentType.objects.get(code="TALIYE_HORIN"))
        self.assertEqual(self.move([p], self.escort).status_code, 400)

    def test_overview_shows_vacancies_and_rank_order_gaps(self):
        self.assertEqual(set(self.overview()["PPG-HORIN-ESCORT"]["gaps"]), {"commander_vacant", "deputy_vacant"})
        lead = self.person("Horin Lead", self.escort, rank="PPG-10")
        junior = self.person("Horin Member", self.escort, rank="PPG-03")
        senior = self.person("Too Senior", self.escort, rank="PPG-10")  # same rank as the leader
        CommandAppointment.objects.create(personnel=lead, org_unit=self.escort, effective_from=date.today(),
                                          appointment_type=AppointmentType.objects.get(code="TALIYE_HORIN"))
        h = self.overview()["PPG-HORIN-ESCORT"]
        self.assertEqual(h["commander"]["person"]["full_name"], "Horin Lead")
        self.assertIn("deputy_vacant", h["gaps"])
        self.assertIn("commander_not_senior_to_members", h["gaps"])
        self.assertEqual([m["full_name"] for m in h["not_senior"]], ["Too Senior"])
        self.assertNotIn("Horin Member", [m["full_name"] for m in h["not_senior"]])

    def test_readiness_counts_status_and_approved_leave(self):
        from apps.leave.models import LeaveRequest, LeaveType
        kind, _ = LeaveType.objects.get_or_create(code="TEST_ANNUAL", defaults={"name_en": "Test annual"})
        a, b = self.person("Ready", self.escort), self.person("On Leave", self.escort)
        self.person("Suspended One", self.escort, status="suspended")
        LeaveRequest.objects.create(personnel=b, org_unit=self.escort, leave_type=kind, status="approved", start_date=date.today(), end_date=date.today())
        h = self.overview()["PPG-HORIN-ESCORT"]
        self.assertEqual(h["strength"], 3)
        self.assertEqual(h["by_status"], {"active": 2, "suspended": 1})
        self.assertEqual((h["available_today"], h["on_approved_leave_today"]), (1, 1))
