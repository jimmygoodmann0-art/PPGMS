"""WhatsApp sender payloads: plain document inside the 24 hour window, approved template outside it. No network is used."""
import json
import os
import urllib.parse
from unittest import mock

from django.test import SimpleTestCase

from apps.attendance import whatsapp
from apps.attendance.sms import SmsError

LINK = "https://example.org/api/v1/internal/attendance-reports/pdf/tok/"
META = {"PPGMS_WHATSAPP_PROVIDER": "meta", "PPGMS_WHATSAPP_TOKEN": "tok", "PPGMS_WHATSAPP_PHONE_ID": "99"}
TWILIO = {"PPGMS_WHATSAPP_PROVIDER": "twilio", "TWILIO_ACCOUNT_SID": "ACx", "TWILIO_AUTH_TOKEN": "t", "PPGMS_WHATSAPP_FROM": "+14155238886"}
CLEAN = {k: "" for k in ("PPGMS_WHATSAPP_TEMPLATE", "PPGMS_WHATSAPP_CONTENT_SID", "PPGMS_WHATSAPP_TEMPLATE_LANG")}


def sent(env, **extra):
    with mock.patch.dict(os.environ, {**CLEAN, **env, **extra}), \
            mock.patch.object(whatsapp, "_post", return_value=(200, json.dumps({"messages": [{"id": "wamid.1"}], "sid": "SM1"}))) as post:
        ref = whatsapp.send_document("+252907000001", LINK, "ppg-attendance.pdf", "PPG morning attendance:\nPresent 3,   Absent 1.")
    return ref, post.call_args.args


class WhatsAppPayloadTests(SimpleTestCase):
    def test_meta_plain_document_without_a_template(self):
        ref, (url, data, headers) = sent(META)
        body = json.loads(data)
        self.assertEqual((ref, body["type"], body["to"], body["document"]["link"]), ("wamid.1", "document", "252907000001", LINK))
        self.assertTrue(url.endswith("/99/messages"))
        self.assertEqual(headers["Authorization"], "Bearer tok")

    def test_meta_template_carries_the_pdf_in_the_header_and_a_one_line_summary(self):
        _, (_, data, _) = sent(META, PPGMS_WHATSAPP_TEMPLATE="attendance_report")
        t = json.loads(data)["template"]
        self.assertEqual((json.loads(data)["type"], t["name"], t["language"]["code"]), ("template", "attendance_report", "en"))
        header, body = t["components"]
        self.assertEqual(header["parameters"][0]["document"]["link"], LINK)
        self.assertEqual(body["parameters"][0]["text"], "PPG morning attendance: Present 3, Absent 1.")  # no line breaks or runs of spaces

    def test_twilio_plain_media_and_content_template(self):
        _, (_, data, _) = sent(TWILIO)
        form = urllib.parse.parse_qs(data.decode())
        self.assertEqual((form["MediaUrl"], form["To"]), ([LINK], ["whatsapp:+252907000001"]))
        _, (_, data, _) = sent(TWILIO, PPGMS_WHATSAPP_CONTENT_SID="HX123")
        form = urllib.parse.parse_qs(data.decode())
        self.assertEqual(form["ContentSid"], ["HX123"])
        self.assertEqual(json.loads(form["ContentVariables"][0])["2"], LINK)
        self.assertNotIn("MediaUrl", form)

    def test_uses_template_and_refusals(self):
        with mock.patch.dict(os.environ, {**CLEAN, **META, "PPGMS_WHATSAPP_TEMPLATE": "x"}):
            self.assertTrue(whatsapp.uses_template())
        with mock.patch.dict(os.environ, {**CLEAN, **META}):
            self.assertFalse(whatsapp.uses_template())
            with self.assertRaises(SmsError):
                whatsapp.send_document("+252907000001", "http://insecure.example/x", "f.pdf", "c")  # links must be https
        with mock.patch.dict(os.environ, {**CLEAN, **META}), mock.patch.object(whatsapp, "_post", return_value=(400, "outside window")):
            with self.assertRaises(SmsError):
                whatsapp.send_document("+252907000001", LINK, "f.pdf", "c")
