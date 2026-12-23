"""Reminder, leave digest, failed-send alert, weekly and monthly reports, Somali wording. Synthetic data; no network."""
import os
from datetime import timedelta
from unittest import mock

from rest_framework.test import APIClient

from apps.attendance import daily_report, notices, period_reports, report_lang, sms, whatsapp
from apps.attendance.models import ReportDelivery
from apps.leave.models import LeaveRequest, LeaveType

from .test_daily_report import DAY, TOKEN, ReportBase
from .test_daily_pdf import WA_ENV


class WaBase(ReportBase):
    def setUp(self):
        super().setUp()
        env = mock.patch.dict(os.environ, {**WA_ENV, "PPGMS_REPORT_LANG": "en", "PPGMS_ALERT_PHONE": ""})
        env.start()
        self.addCleanup(env.stop)
        self.build()


class ReminderAndLeaveTests(WaBase):
    def test_only_a_horin_with_nothing_recorded_is_reminded_once(self):
        day = DAY + timedelta(days=1)  # nothing recorded for anyone
        with mock.patch.object(whatsapp, "send_text", return_value="") as send:
            first = notices.reminder(day)
            again = notices.reminder(day)
        self.assertEqual(sorted(r["unit"] for r in first), ["PPG-HORIN-ESCORT", "PPG-HORIN-RESERVE"])
        self.assertEqual(send.call_count, 2)
        self.assertEqual({r["status"] for r in again}, {"already_sent"})
        self.assertNotIn("PPG-HORIN-ESCORT", [r["unit"] for r in notices.reminder(DAY, dry_run=True)])  # it has records

    def test_leave_requests_waiting_are_reported_to_the_horin_leader(self):
        kind, _ = LeaveType.objects.get_or_create(code="TEST_ANNUAL", defaults={"name_en": "Test annual"})
        person = self.person("PPG-HORIN-ESCORT-K1", "Waiting Soldier")
        LeaveRequest.objects.create(personnel=person, org_unit=person.org_unit, leave_type=kind, start_date=DAY, end_date=DAY)
        out = notices.leave_alerts(DAY, dry_run=True)
        self.assertEqual([r["unit"] for r in out], ["PPG-HORIN-ESCORT"])
        self.assertIn("1 leave request(s)", out[0]["body"])


class FailedSendAlertTests(WaBase):
    def test_a_failure_is_a_problem_but_a_missing_sms_provider_is_not(self):
        rows = [{"unit": "PPG", "status": "skipped", "detail": "SMS provider not configured"},
                {"unit": "PPG", "channel": "whatsapp", "status": "failed"}]
        self.assertEqual(len(notices.problems(rows)), 1)
        with mock.patch.dict(os.environ, {"PPGMS_ALERT_PHONE": "+252907000099"}), mock.patch.object(whatsapp, "send_text") as send:
            self.assertTrue(notices.alert_operator(rows))
        self.assertIn("did not arrive", send.call_args.args[1])

    def test_no_alert_without_problems_or_an_alert_number(self):
        with mock.patch.object(whatsapp, "send_text") as send:
            self.assertFalse(notices.alert_operator([{"unit": "PPG", "status": "sent"}]))
            self.assertFalse(notices.alert_operator([{"unit": "PPG", "channel": "whatsapp", "status": "failed"}]))
        send.assert_not_called()


class PeriodReportTests(WaBase):
    def test_weekly_and_monthly_pdfs_name_the_absent_and_count_fines(self):
        unit = daily_report.report_unit_by_code("PPG")
        f = period_reports.figures(unit, "monthly", DAY)
        self.assertGreater(f["absences"], 0)
        self.assertIn(b"Fines per soldier", period_reports.build("monthly", DAY, unit))
        self.assertIn(b"Weekly attendance summary", period_reports.build("weekly", DAY, unit))

    def test_the_commander_gets_it_once(self):
        with mock.patch.object(whatsapp, "send_document", return_value="x") as send:
            first = period_reports.run("weekly", day=DAY)
            again = period_reports.run("weekly", day=DAY)
        self.assertEqual((first[0]["status"], again[0]["status"], send.call_count), ("sent", "already_sent", 1))
        self.assertEqual(ReportDelivery.objects.get(session="weekly").channel, "whatsapp")

    def test_the_run_endpoint_accepts_the_new_jobs_only(self):
        with mock.patch.dict(os.environ, {"PPGMS_CRON_TOKEN": TOKEN}):
            c = APIClient()
            url = "/api/v1/internal/attendance-reports/run/"
            for job in ("reminder", "weekly", "monthly"):
                r = c.post(url, {"session": job, "dry_run": True}, format="json", HTTP_X_CRON_TOKEN=TOKEN)
                self.assertEqual((r.status_code, r.data["problems"]), (200, 0), r.data)
            self.assertEqual(c.post(url, {"session": "hourly"}, format="json", HTTP_X_CRON_TOKEN=TOKEN).status_code, 400)


class SomaliTests(WaBase):
    def test_somali_wording_is_used_only_when_selected(self):
        self.assertIn("Present", daily_report.run("morning", day=DAY, dry_run=True)[0]["body"])
        with mock.patch.dict(os.environ, {"PPGMS_REPORT_LANG": "so"}):
            body = daily_report.run("morning", day=DAY, dry_run=True)[0]["body"]
            self.assertIn("Joogay", body)
            self.assertNotIn("Present", body)
            self.assertEqual(report_lang.tr("Absent"), "Maqan")
