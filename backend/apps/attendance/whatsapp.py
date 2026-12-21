"""Sending the PDF report as a WhatsApp document. The system has no WhatsApp service of its own: the institution gives the server the
credentials of a WhatsApp Business provider. PPGMS_WHATSAPP_PROVIDER selects it. Empty = the WhatsApp step is off and nothing is recorded; set but incomplete = recorded as "skipped".

  meta    WhatsApp Cloud API:  PPGMS_WHATSAPP_TOKEN (permanent access token), PPGMS_WHATSAPP_PHONE_ID (the sending number's ID)
  twilio  Twilio WhatsApp:     TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, PPGMS_WHATSAPP_FROM (the sender, e.g. +14155238886)

Both fetch the PDF from a short-lived signed link on this site (see report_views), so PPGMS_PUBLIC_URL (or Render's own address) must be
set. IMPORTANT, a WhatsApp rule: a business may only start a conversation with an approved message template; free-form documents are
delivered only to a person who messaged the business number in the last 24 hours. The commander should message the number once a day,
or the institution must register a template with the provider. A refused send is recorded as "failed" with the provider's reason.
"""
import base64
import json
import os
import urllib.parse

from .sms import SmsError, _post


def provider():
    return os.environ.get("PPGMS_WHATSAPP_PROVIDER", "").strip().lower()


def configured():
    p, env = provider(), os.environ.get
    if p == "meta":
        return bool(env("PPGMS_WHATSAPP_TOKEN") and env("PPGMS_WHATSAPP_PHONE_ID"))
    if p == "twilio":
        return bool(env("TWILIO_ACCOUNT_SID") and env("TWILIO_AUTH_TOKEN") and env("PPGMS_WHATSAPP_FROM"))
    return False


def send_document(phone, link, filename, caption):
    """Send one PDF by link. Returns a short provider reference; raises SmsError when it fails. Never logs the link."""
    env, p = os.environ.get, provider()
    if not configured():
        raise SmsError("no_whatsapp_provider")
    if not link.startswith("https://"):
        raise SmsError("public link must be https (set PPGMS_PUBLIC_URL)")
    if p == "meta":
        body = {"messaging_product": "whatsapp", "to": phone.lstrip("+"), "type": "document",
                "document": {"link": link, "filename": filename, "caption": caption[:900]}}
        status, text = _post(f"https://graph.facebook.com/v20.0/{env('PPGMS_WHATSAPP_PHONE_ID')}/messages", json.dumps(body).encode(),
                             {"Authorization": f"Bearer {env('PPGMS_WHATSAPP_TOKEN')}", "Content-Type": "application/json"})
        if status // 100 != 2:
            raise SmsError(f"whatsapp {status}: {text[:140]}")
        try:
            return json.loads(text)["messages"][0]["id"][:40]
        except (ValueError, KeyError, IndexError):
            return ""
    if p == "twilio":
        sid = env("TWILIO_ACCOUNT_SID")
        form = {"To": f"whatsapp:{phone}", "From": f"whatsapp:{env('PPGMS_WHATSAPP_FROM')}", "Body": caption[:1500], "MediaUrl": link}
        auth = base64.b64encode(f"{sid}:{env('TWILIO_AUTH_TOKEN')}".encode()).decode()
        status, text = _post(f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",
                             urllib.parse.urlencode(form).encode(), {"Authorization": f"Basic {auth}"})
        if status // 100 != 2:
            raise SmsError(f"twilio whatsapp {status}: {text[:140]}")
        try:
            return json.loads(text).get("sid", "")[:40]
        except ValueError:
            return ""
    raise SmsError("unknown_whatsapp_provider")
