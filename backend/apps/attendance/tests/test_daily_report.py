"""Morning / afternoon attendance SMS reports and the attendance fine. Synthetic data only."""
import os
from datetime import date, timedelta
from decimal import Decimal
from unittest import mock

from django.utils import timezone
from rest_framework.test import APIClient

from apps.attendance import daily_report, fines, sms
from apps.attendance.models import AbsenceReason, AttendanceRecord, ReportDelivery
from apps.core.testing import BaseApiTest
from apps.organization.models import OrganizationalUnit as OU
from apps.payroll import services as pay
from apps.payroll.models import PayrollLine, SalaryProfile
from apps.personnel import services as psvc
from apps.personnel.models import Personnel
from apps.ranks.models import Rank

DAY = date(2026, 3, 5)
TOKEN = "cron-token-0123456789abcdef-xyz"
ENV = {"PPGMS_ATTENDANCE_FINES_FROM": "2026-03-01", "PPGMS_ATTENDANCE_FINE_USD": "5", "PPGMS_REPORT_RECIPIENTS": ""}


class ReportBase(BaseApiTest):
    def setUp(self):
        super().setUp()
        self.env = mock.patch.dict(os.environ, ENV)
        self.env.start()
        self.addCleanup(self.env.stop)
        self.n = 0

    def person(self, unit, name, rank="PPG-02", phone=None, status="active"):
        self.n += 1
        p = psvc.create_personnel(None, full_name=name, phone=phone if phone is not None else f"+25290900{self.n:04d}",
                                  service_number=f"T-{self.n:03d}", org_unit=OU.objects.get(code=unit),
                                  rank=Rank.objects.get(branch__code="PPG", code=rank), status=status, effective_date=None,
                                  reason="test")
        return p

    def mark(self, person, status, reason=None, day=DAY):
        return AttendanceRecord.objects.create(
            personnel=person, org_unit=person.org_unit, report_date=day, status=status,
            reason=AbsenceReason.objects.get(code=reason) if reason else None)

    def build(self):
        self.cmdr = self.person("PPG", "Guard Commander", rank="PPG-10")
        self.leader = self.person("PPG-HORIN-ESCORT", "Escort Leader", rank="PPG-09")
        self.leader2 = self.person("PPG-HORIN-RESERVE", "Reserve Leader", rank="PPG-09")
        self.s = [self.person("PPG-HORIN-ESCORT-K1", f"Soldier Number{i}") for i in range(1, 7)]
        self.mark(self.s[0], "absent")                       # fined: no reason
        self.mark(self.s[1], "absent", "illness")            # excused
        self.mark(self.s[2], "on_leave")
        self.mark(self.s[3], "present")
        self.mark(self.s[4], "absent", "unexplained")        # fined
        # s[5] not recorded


class FineTests(ReportBase):
    def test_who_is_fined(self):
        self.build()
        self.assertEqual(sorted(fines.fined_records(DAY, DAY).values_list("personnel__service_number", flat=True)),
                         sorted([self.s[0].service_number, self.s[4].service_number]))
        self.assertEqual(fines.fine_days_by_person(DAY, DAY), {self.s[0].pk: 1, self.s[4].pk: 1})

    def test_one_fine_per_day_even_if_listed_twice(self):
        self.build()
        self.assertEqual(fines.fined_records(DAY, DAY).filter(personnel=self.s[0]).count(), 1)  # one current record per soldier per day

    def test_amended_record_removes_the_fine(self):
        self.build()
        old = AttendanceRecord.objects.get(personnel=self.s[0], report_date=DAY)
        AttendanceRecord.objects.filter(pk=old.pk).update(superseded_at=timezone.now())
        self.mark(self.s[0], "present")
        self.assertNotIn(self.s[0].pk, fines.fine_days_by_person(DAY, DAY))

    def test_nothing_before_the_start_date_and_switch_off(self):
        self.build()
        with mock.patch.dict(os.environ, {"PPGMS_ATTENDANCE_FINES_FROM": "2026-03-06"}):
            self.assertEqual(fines.fine_days_by_person(DAY, DAY), {})
        with mock.patch.dict(os.environ, {"PPGMS_ATTENDANCE_FINES": "0"}):
            self.assertEqual(fines.fine_days_by_person(DAY, DAY), {})

    def test_payroll_deducts_the_fine(self):
        self.build()
        extra = self.mark(self.s[0], "absent", day=DAY + timedelta(days=1))  # second fined day for s[0]
        SalaryProfile.objects.create(personnel=self.s[0], base_amount=Decimal("100"), currency="USD", effective_from=date(2026, 1, 1),
                                     authority_ref="t", status="approved", decided_by_id=self.cmdr.pk)
        SalaryProfile.objects.create(personnel=self.s[3], base_amount=Decimal("100"), currency="USD", effective_from=date(2026, 1, 1),
                                     authority_ref="t", status="approved", decided_by_id=self.cmdr.pk)
        SalaryProfile.objects.create(personnel=self.s[4], base_amount=Decimal("100"), currency="EUR", effective_from=date(2026, 1, 1),
                                     authority_ref="t", status="approved", decided_by_id=self.cmdr.pk)
        user = self.make_user("payofficer", "payroll_officer")
        run = pay.prepare_run(user, 2026, 3)
        line = PayrollLine.objects.get(run=run, personnel=self.s[0])
        self.assertEqual((line.deductions, line.calculated_net), (Decimal("10.00"), Decimal("90.00")))
        self.assertEqual(PayrollLine.objects.get(run=run, personnel=self.s[3]).deductions, Decimal("0"))
        self.assertEqual(PayrollLine.objects.get(run=run, personnel=self.s[4]).deductions, Decimal("0"))  # EUR salary: not converted
        codes = {(e["service_number"], e["code"]) for e in run.exceptions}
        self.assertIn((self.s[0].service_number, "attendance_fines_deducted"), codes)
        self.assertIn((self.s[4].service_number, "attendance_fines_not_applied_currency"), codes)


class ReportTests(ReportBase):
    def test_dry_run_builds_messages_for_each_leader_and_the_commander(self):
        self.build()
        res = {r["unit"]: r for r in daily_report.run("afternoon", day=DAY, dry_run=True)}
        self.assertEqual(set(res), {"PPG", "PPG-HORIN-ESCORT", "PPG-HORIN-RESERVE"})
        esc = res["PPG-HORIN-ESCORT"]["body"]
        self.assertIn("AFTERNOON", esc)
        self.assertIn("Present 1, Absent 3, Leave 1, Not recorded 2", esc)  # the leader himself has no record either
        self.assertIn("Fined today: 2 x $5 = $10", esc)
        self.assertIn(self.s[0].service_number, esc)
        self.assertIn("*excused", esc)
        self.assertEqual(ReportDelivery.objects.count(), 0)  # a dry run records nothing

    def test_sending_is_idempotent_and_recorded(self):
        self.build()
        with mock.patch.object(sms, "configured", return_value=True), mock.patch.object(sms, "send_sms", return_value="ref1") as send:
            first = daily_report.run("morning", day=DAY)
            self.assertEqual([r["status"] for r in first], ["sent"] * 3)
            self.assertEqual(send.call_count, 3)
            again = daily_report.run("morning", day=DAY)
            self.assertEqual([r["status"] for r in again], ["already_sent"] * 3)
            self.assertEqual(send.call_count, 3)
            daily_report.run("afternoon", day=DAY)
            self.assertEqual(send.call_count, 6)
        row = ReportDelivery.objects.filter(session="morning", org_unit__code="PPG-HORIN-ESCORT").get()
        self.assertEqual(row.status, "sent")
        self.assertNotIn(self.leader.phone, row.phone_masked)

    def test_failed_send_is_retried_next_time(self):
        self.build()
        with mock.patch.object(sms, "configured", return_value=True), \
                mock.patch.object(sms, "send_sms", side_effect=sms.SmsError("network: down")):
            self.assertEqual({r["status"] for r in daily_report.run("morning", day=DAY)}, {"failed"})
        with mock.patch.object(sms, "configured", return_value=True), mock.patch.object(sms, "send_sms", return_value=""):
            self.assertEqual({r["status"] for r in daily_report.run("morning", day=DAY)}, {"sent"})
        self.assertEqual(ReportDelivery.objects.filter(session="morning").count(), 3)  # the failed rows were updated, not duplicated

    def test_without_a_provider_reports_are_recorded_as_skipped(self):
        self.build()
        with mock.patch.dict(os.environ, {"PPGMS_SMS_PROVIDER": ""}):
            res = daily_report.run("afternoon", day=DAY)
        self.assertEqual({r["status"] for r in res}, {"skipped"})
        self.assertEqual(ReportDelivery.objects.filter(status="skipped").count(), 3)

    def test_fining_starts_with_the_first_afternoon_report_when_no_date_is_set(self):
        self.build()
        with mock.patch.dict(os.environ, {"PPGMS_ATTENDANCE_FINES_FROM": "", "PPGMS_SMS_PROVIDER": ""}):
            self.assertIsNone(fines.fines_start())
            self.assertEqual(fines.fine_days_by_person(DAY, DAY), {})
            daily_report.run("afternoon", day=DAY)
            self.assertEqual(fines.fines_start(), DAY)
            self.assertEqual(len(fines.fine_days_by_person(DAY, DAY)), 2)

    def test_named_recipients_and_phone_normalisation(self):
        self.build()
        other = self.person("PPG-HORIN-ESCORT-K1", "Named Person", rank="PPG-05", phone="0090 5551 234")  # not a valid number
        with mock.patch.dict(os.environ, {"PPGMS_REPORT_RECIPIENTS": f"PPG-HORIN-ESCORT={other.service_number}"}):
            res = {r["unit"]: r for r in daily_report.run("morning", day=DAY, dry_run=True)}
        self.assertIn("Named Person", res["PPG-HORIN-ESCORT"]["recipient"])
        self.assertEqual(sms.normalize_phone("+252 90 801 4107"), "+252908014107")
        self.assertEqual(sms.normalize_phone("908014107"), "+252908014107")
        self.assertEqual(sms.normalize_phone("12"), "")

    def test_message_stays_within_three_sms_even_with_many_absentees(self):
        self.build()
        for i in range(40):
            self.mark(self.person("PPG-HORIN-ESCORT-K1", f"Longname Soldieranother{i}"), "absent")
        res = {r["unit"]: r for r in daily_report.run("afternoon", day=DAY, dry_run=True)}
        body = res["PPG-HORIN-ESCORT"]["body"]
        self.assertLessEqual(len(body), 459)
        self.assertIn("more)", body)
        self.assertLessEqual(res["PPG-HORIN-ESCORT"]["segments"], 3)


class EndpointTests(ReportBase):
    URL = "/api/v1/internal/attendance-reports/run/"

    def test_needs_the_token(self):
        self.build()
        with mock.patch.dict(os.environ, {"PPGMS_CRON_TOKEN": TOKEN}):
            self.assertEqual(APIClient().post(self.URL, {"session": "morning"}, format="json").status_code, 404)
            self.assertEqual(APIClient().post(self.URL, {"session": "morning"}, format="json", HTTP_X_CRON_TOKEN="wrong").status_code, 404)
        with mock.patch.dict(os.environ, {"PPGMS_CRON_TOKEN": ""}):
            self.assertEqual(APIClient().post(self.URL, {"session": "morning"}, format="json", HTTP_X_CRON_TOKEN=TOKEN).status_code, 404)

    def test_status_and_dry_run_with_the_token(self):
        self.build()
        with mock.patch.dict(os.environ, {"PPGMS_CRON_TOKEN": TOKEN}):
            st = APIClient().get(self.URL, HTTP_X_CRON_TOKEN=TOKEN)
            self.assertEqual(st.status_code, 200)
            self.assertEqual(st.json()["fines"]["amount_usd"], "5.00")
            self.assertEqual(len(st.json()["recipients"]), 3)
            self.assertNotIn(self.leader.phone, str(st.json()))
            r = APIClient().post(self.URL, {"session": "morning", "date": DAY.isoformat(), "dry_run": True}, format="json",
                                 HTTP_X_CRON_TOKEN=TOKEN)
            self.assertEqual(r.status_code, 200)
            self.assertEqual({x["status"] for x in r.json()["results"]}, {"dry_run"})
            bad = APIClient().post(self.URL, {"session": "noon"}, format="json", HTTP_X_CRON_TOKEN=TOKEN)
            self.assertEqual(bad.status_code, 400)
