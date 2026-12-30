"""Presence flags, ID cards, sealed reports and the WhatsApp roll call. Synthetic data; no network."""
import hashlib
import hmac
import json
import os
from unittest import mock

from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from rest_framework.test import APIClient

from apps.attendance import chatroll, daily_pdf, trust, whatsapp
from apps.attendance.models import AttendanceRecord, PresenceCheck, ReportSeal
from apps.personnel.models import Personnel

from .test_daily_report import DAY, ReportBase

PHONE = "+252907000555"


class TrustBase(ReportBase):
    def setUp(self):
        super().setUp()
        self.build()
        self.leader = self.make_user("leader9", "horin_leader", unit="PPG-HORIN-ESCORT")


class FlagAndCardTests(TrustBase):
    def test_a_scanned_card_clears_the_not_verified_flag(self):
        person = self.person("PPG-HORIN-ESCORT-K1", "Card Holder")
        codes = dict(trust.flags(Personnel.objects.filter(pk=person.pk)))[person]
        self.assertIn("not_verified_in_person", codes)
        url = f"/api/v1/presence/card/{trust.card_token(person)}/"
        c = self.client_for(self.leader)
        self.assertEqual(c.get(url).data["full_name"], "Card Holder")
        self.assertEqual(c.post(url, {}, format="json").status_code, 201)
        self.assertEqual(PresenceCheck.objects.count(), 1)
        self.assertNotIn("not_verified_in_person", dict(trust.flags(Personnel.objects.filter(pk=person.pk))).get(person, []))

    def test_reports_are_green_and_printed_cards_keep_the_look_already_in_use(self):
        green, navy = b"0.027 0.322 0.169 rg", b"0.070 0.120 0.220 rg"
        cards = trust.cards_pdf([self.person("PPG-HORIN-ESCORT-K1", "Card Holder")], "https://example.org")
        report = daily_pdf.build("morning", DAY)
        self.assertEqual((navy in cards, green in cards), (True, False))
        self.assertEqual((navy in report, green in report), (False, True))

    def test_cards_are_useless_without_the_right_leader(self):
        person = self.person("PPG-HORIN-RESERVE", "Other Horin")
        url = f"/api/v1/presence/card/{trust.card_token(person)}/"
        self.assertEqual(self.client_for(self.leader).get(url).status_code, 404)
        self.assertIn(APIClient().get(url).status_code, (401, 403))
        self.assertIsNone(trust.read_card("forged"))


class SealTests(TrustBase):
    def test_only_the_unchanged_file_verifies(self):
        with mock.patch.dict(os.environ, {"PPGMS_PUBLIC_URL": "https://example.org"}):
            pdf = daily_pdf.build("afternoon", DAY)
        url = f"/api/v1/verify/{ReportSeal.objects.get().code}/"
        c = APIClient()
        self.assertIn(b"Issued by PPGMS", c.get(url).content)
        self.assertNotIn(b"Soldier Number", c.get(url).content)
        self.assertIn(b"genuine and unchanged", c.post(url, {"file": SimpleUploadedFile("r.pdf", pdf)}).content)
        self.assertIn(b"does NOT match", c.post(url, {"file": SimpleUploadedFile("r.pdf", pdf + b" ")}).content)
        self.assertEqual(c.get("/api/v1/verify/nothing/").status_code, 404)


class ChatRollCallTests(TrustBase):
    def setUp(self):
        super().setUp()
        env = mock.patch.dict(os.environ, {"PPGMS_ROLLCALL_SENDERS": f"{PHONE}=leader9", "PPGMS_WHATSAPP_APP_SECRET": "s",
                                           "PPGMS_REPORT_LANG": "en"})
        env.start()
        self.addCleanup(env.stop)
        self.away = self.person("PPG-HORIN-ESCORT-K1", "Away Soldier")

    def test_nothing_is_saved_until_yes(self):
        reply = chatroll.handle(PHONE, f"ABSENT {self.away.service_number}")
        self.assertIn("Away Soldier", reply)
        self.assertFalse(AttendanceRecord.objects.filter(report_date=timezone.localdate()).exists())
        self.assertIn("Saved", chatroll.handle(PHONE, "yes"))
        self.assertEqual(AttendanceRecord.objects.get(personnel=self.away).status, "absent")
        self.assertIn("nothing waiting", chatroll.handle(PHONE, "yes"))

    def test_unknown_numbers_and_unlisted_senders_change_nothing(self):
        self.assertIn("Nothing was saved", chatroll.handle(PHONE, "ABSENT 999999"))
        self.assertIsNone(chatroll.handle("+252907000999", "ALL"))

    def test_the_webhook_requires_metas_signature(self):
        body = json.dumps({"entry": [{"changes": [{"value": {"messages": [
            {"type": "text", "from": PHONE[1:], "text": {"body": "ALL"}}]}}]}]}).encode()
        url, c = "/api/v1/internal/whatsapp/webhook/", APIClient()
        with mock.patch.object(whatsapp, "send_text") as send:
            self.assertEqual(c.post(url, body, content_type="application/json", HTTP_X_HUB_SIGNATURE_256="sha256=bad").status_code, 404)
            sig = "sha256=" + hmac.new(b"s", body, hashlib.sha256).hexdigest()
            self.assertEqual(c.post(url, body, content_type="application/json", HTTP_X_HUB_SIGNATURE_256=sig).status_code, 200)
        self.assertEqual(send.call_count, 1)
