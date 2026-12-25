"""Horin leader accounts, the roll call they use, and the evening-before duty message. Synthetic data; no network."""
import os
from datetime import timedelta
from unittest import mock

from apps.attendance import notices, whatsapp
from apps.leave.models import RosterShift

from .test_daily_pdf import WA_ENV
from .test_daily_report import DAY, ReportBase


class HorinLeaderTests(ReportBase):
    def setUp(self):
        super().setUp()
        self.build()
        self.client = self.client_for(self.make_user("leader1", "horin_leader", unit="PPG-HORIN-ESCORT"))

    def test_the_leader_is_offered_only_their_own_horin(self):
        r = self.client.get("/api/v1/attendance/my-horin/")
        self.assertEqual((r.status_code, [h["code"] for h in r.data["results"]]), (200, ["PPG-HORIN-ESCORT"]))

    def test_the_leader_cannot_read_or_record_the_other_horin(self):
        other = self.unit("PPG-HORIN-RESERVE")
        self.assertEqual(self.client.get(f"/api/v1/attendance/roll/?org_unit={other.pk}").status_code, 400)
        r = self.client.post("/api/v1/attendance/record/", {"org_unit": str(other.pk), "date": DAY.isoformat(), "entries": []}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_the_leader_has_no_personnel_list_or_payroll(self):
        self.assertEqual(self.client.get("/api/v1/personnel/").status_code, 403)
        self.assertEqual(self.client.get("/api/v1/payroll/runs/").status_code, 403)


class DutyRosterMessageTests(ReportBase):
    def setUp(self):
        super().setUp()
        env = mock.patch.dict(os.environ, {**WA_ENV, "PPGMS_ROSTER_MESSAGES": "1", "PPGMS_SHIFT_HOURS": "", "PPGMS_REPORT_LANG": "en"})
        env.start()
        self.addCleanup(env.stop)
        self.build()
        self.tomorrow = DAY + timedelta(days=1)
        self.on = self.person("PPG-HORIN-ESCORT-K1", "Duty Soldier")
        self.off = self.person("PPG-HORIN-ESCORT-K1", "Resting Soldier")
        for person, shift, post in ((self.on, "night", "Main gate"), (self.off, "off", "")):
            RosterShift.objects.create(personnel=person, org_unit=person.org_unit, duty_date=self.tomorrow, shift=shift, post=post)

    def test_only_people_on_duty_get_their_own_shift_once(self):
        with mock.patch.object(whatsapp, "send_text", return_value="") as send:
            first = notices.duty_roster(self.tomorrow)
            again = notices.duty_roster(self.tomorrow)
        self.assertEqual(([r["recipient"] for r in first], send.call_count), (["Duty Soldier"], 1))
        self.assertIn("night shift", send.call_args.args[1])
        self.assertIn("Main gate", send.call_args.args[1])
        self.assertNotIn("Time:", send.call_args.args[1])  # no hours are assumed
        self.assertEqual(again[0]["status"], "already_sent")

    def test_hours_are_shown_when_configured(self):
        with mock.patch.dict(os.environ, {"PPGMS_SHIFT_HOURS": "night=18:00-06:00"}):
            body = notices.duty_roster(self.tomorrow, dry_run=True)[0]["body"]
        self.assertIn("18:00-06:00", body)

    def test_nothing_is_sent_until_switched_on(self):
        with mock.patch.dict(os.environ, {"PPGMS_ROSTER_MESSAGES": ""}), mock.patch.object(whatsapp, "send_text") as send:
            self.assertEqual(notices.duty_roster(self.tomorrow)[0]["status"], "off")
        send.assert_not_called()
