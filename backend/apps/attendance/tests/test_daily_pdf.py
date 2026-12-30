"""The complete PDF report for the Guard commander (WhatsApp) and the short SMS. Synthetic data only."""
import os
from unittest import mock

from rest_framework.test import APIClient

from apps.attendance import daily_pdf, daily_report, sms, whatsapp
from apps.attendance.models import ReportDelivery

from .test_daily_report import DAY, TOKEN, ReportBase

WA_ENV = {"PPGMS_WHATSAPP_PROVIDER": "meta", "PPGMS_WHATSAPP_TOKEN": "t", "PPGMS_WHATSAPP_PHONE_ID": "1",
          "PPGMS_PUBLIC_URL": "https://example.org"}


class PdfContentTests(ReportBase):
    def test_pdf_lists_every_absent_soldier_by_name_with_fine_status(self):
        self.build()
        pdf = daily_pdf.build("afternoon", DAY)
        self.assertTrue(pdf.startswith(b"%PDF"))
        for needle in (b"Daily attendance report", b"Soldier Number1", b"Soldier Number2", b"Soldier Number5",
                       b"FINED", b"$5.00", b"Excused", b"Attendance not recorded", b"Soldier Number6"):
            self.assertIn(needle, pdf)
        self.assertNotIn(b"Soldier Number4", pdf.split(b"(Absent \\(")[1].split(b"On leave")[0])  # present soldier is not listed as absent

    def test_morning_pdf_says_the_fine_comes_at_close_of_day(self):
        self.build()
        self.assertIn(b"morning, so far", daily_pdf.build("morning", DAY))

    def test_the_sms_stays_short_and_has_no_names(self):
        self.build()
        rows = [r for r in daily_report.run("afternoon", day=DAY, dry_run=True) if r["unit"] == "PPG"]
        self.assertNotIn("Soldier Number", rows[0]["body"])
        self.assertLessEqual(rows[0]["segments"], 3)


class WhatsAppTests(ReportBase):
    def setUp(self):
        super().setUp()
        env = mock.patch.dict(os.environ, WA_ENV)
        env.start()
        self.addCleanup(env.stop)

    def test_off_unless_a_provider_is_chosen(self):
        self.build()
        with mock.patch.dict(os.environ, {"PPGMS_WHATSAPP_PROVIDER": ""}):
            res = daily_report.run("morning", day=DAY, dry_run=True)
        self.assertFalse([r for r in res if r.get("channel") == "whatsapp"])

    def test_dry_run_proves_the_pdf_builds_and_hides_the_link(self):
        self.build()
        res = [r for r in daily_report.run("morning", day=DAY, dry_run=True) if r.get("channel") == "whatsapp"]
        self.assertEqual(sorted(r["unit"] for r in res), ["PPG", "PPG-HORIN-ESCORT", "PPG-HORIN-RESERVE"])  # commander + each Horin leader
        self.assertTrue(all(r["pdf_bytes"] > 500 for r in res))
        self.assertNotIn("http", str(res))
        self.assertEqual(ReportDelivery.objects.count(), 0)

    def test_sent_once_per_day_and_recorded_apart_from_the_sms(self):
        self.build()
        with mock.patch.object(sms, "configured", return_value=True), mock.patch.object(sms, "send_sms", return_value=""), \
                mock.patch.object(whatsapp, "send_document", return_value="wamid1") as wa:
            first = daily_report.run("morning", day=DAY)
            self.assertEqual(sorted((r.get("channel", "sms"), r["status"]) for r in first),
                             [("sms", "sent")] * 3 + [("whatsapp", "sent")] * 3)
            self.assertEqual(wa.call_count, 3)
            links = {c.args[1].rstrip("/").rsplit("/", 1)[1] for c in wa.call_args_list}
            self.assertEqual({daily_pdf.read_token(t) for t in links},
                             {("morning", DAY, "PPG"), ("morning", DAY, "PPG-HORIN-ESCORT"), ("morning", DAY, "PPG-HORIN-RESERVE")})
            self.assertTrue(all(c.args[1].startswith("https://example.org/api/v1/internal/attendance-reports/pdf/") for c in wa.call_args_list))
            again = daily_report.run("morning", day=DAY)
            self.assertIn("already_sent", {r["status"] for r in again})
            self.assertEqual(wa.call_count, 3)
        self.assertEqual(ReportDelivery.objects.filter(channel="whatsapp").count(), 3)
        self.assertEqual(ReportDelivery.objects.filter(channel="sms").count(), 3)

    def test_a_refused_send_is_recorded_and_retried(self):
        self.build()
        with mock.patch.object(sms, "configured", return_value=True), mock.patch.object(sms, "send_sms", return_value=""):
            with mock.patch.object(whatsapp, "send_document", side_effect=sms.SmsError("whatsapp 400: outside the 24 hour window")):
                res = daily_report.run("morning", day=DAY)
            self.assertEqual({r["status"] for r in res if r.get("channel") == "whatsapp"}, {"failed"})
            with mock.patch.object(whatsapp, "send_document", return_value="ok"):
                res = daily_report.run("morning", day=DAY)
            self.assertEqual({r["status"] for r in res if r.get("channel") == "whatsapp"}, {"sent"})
        self.assertEqual(ReportDelivery.objects.filter(channel="whatsapp").count(), 3)  # updated, not duplicated

    def test_skipped_without_a_public_address(self):
        self.build()
        with mock.patch.dict(os.environ, {"PPGMS_PUBLIC_URL": "", "RENDER_EXTERNAL_URL": ""}), \
                mock.patch.object(sms, "configured", return_value=False):
            res = [r for r in daily_report.run("morning", day=DAY) if r.get("channel") == "whatsapp"]
        self.assertEqual({r["status"] for r in res}, {"skipped"})
        self.assertTrue(all("PPGMS_PUBLIC_URL" in r["detail"] for r in res))


class HorinPdfTests(ReportBase):
    def test_a_horin_leaders_pdf_covers_only_their_horin(self):
        self.build()
        other = self.person("PPG-HORIN-RESERVE", "Reserve Soldier Zed")
        self.mark(other, "absent")
        from apps.organization.models import OrganizationalUnit as OU
        escort = daily_pdf.build("afternoon", DAY, OU.objects.get(code="PPG-HORIN-ESCORT"))
        self.assertIn(b"Soldier Number1", escort)
        self.assertNotIn(b"Reserve Soldier Zed", escort)
        self.assertIn(b"Reserve Soldier Zed", daily_pdf.build("afternoon", DAY))  # the commander sees everyone

    def test_a_link_can_only_name_a_report_unit(self):
        self.build()
        token = daily_pdf.signed_link("morning", DAY, "SOME-OTHER-UNIT").rstrip("/").rsplit("/", 1)[1]
        self.assertEqual(APIClient().get(f"/api/v1/internal/attendance-reports/pdf/{token}/").status_code, 404)


class PdfLinkTests(ReportBase):
    def test_signed_link_serves_the_pdf_and_rejects_forgeries(self):
        self.build()
        with mock.patch.dict(os.environ, WA_ENV):
            token = daily_pdf.signed_link("afternoon", DAY).rstrip("/").rsplit("/", 1)[1]
        c = APIClient()
        ok = c.get(f"/api/v1/internal/attendance-reports/pdf/{token}/")
        self.assertEqual((ok.status_code, ok["Content-Type"]), (200, "application/pdf"))
        self.assertTrue(ok.content.startswith(b"%PDF"))
        self.assertEqual(c.get(f"/api/v1/internal/attendance-reports/pdf/{token[:-3]}abc/").status_code, 404)
        self.assertEqual(c.get("/api/v1/internal/attendance-reports/pdf/not-a-token/").status_code, 404)

    def test_preview_needs_the_cron_token(self):
        self.build()
        url = "/api/v1/internal/attendance-reports/pdf/?session=afternoon&date=2026-03-05"
        with mock.patch.dict(os.environ, {"PPGMS_CRON_TOKEN": TOKEN}):
            c = APIClient()
            self.assertEqual(c.get(url).status_code, 404)
            r = c.get(url, HTTP_X_CRON_TOKEN=TOKEN)
        self.assertEqual((r.status_code, r.content[:4]), (200, b"%PDF"))
