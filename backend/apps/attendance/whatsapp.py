"""Sending the PDF report as a WhatsApp document. The system has no WhatsApp service of its own: the institution gives the server the
credentials of a WhatsApp Business provider. PPGMS_WHATSAPP_PROVIDER selects it. Empty = the WhatsApp step is off and nothing is recorded; set but incomplete = recorded as "skipped".

  meta    WhatsApp Cloud API:  PPGMS_WHATSAPP_TOKEN (permanent access token), PPGMS_WHATSAPP_PHONE_ID (the sending number's ID)
  twilio  Twilio WhatsApp:     TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, PPGMS_WHATSAPP_FROM (the sender, e.g. +14155238886)

Approved templates (so the report arrives without the person messaging the number first; see docs/ATTENDANCE_SMS_REPORTS.md):
  meta    PPGMS_WHATSAPP_TEMPLATE (the approved template's name), PPGMS_WHATSAPP_TEMPLATE_LANG (default "en")
          Template: header = Document, body contains one variable {{1}} (the one-line summary).
  twilio  PPGMS_WHATSAPP_CONTENT_SID (the approved Content Template, "HX..."); variables sent: {{1}} = summary, {{2}} = PDF link.
When a template is set it is always used; otherwise a plain document is sent (delivered only inside the 24 hour window).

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


def uses_template():
    env = os.environ.get
    return bool(env("PPGMS_WHATSAPP_TEMPLATE") if provider() == "meta" else env("PPGMS_WHATSAPP_CONTENT_SID") if provider() == "twilio" else "")


def _variable(text):
    """Template variables may not contain line breaks, tabs or runs of spaces."""
    return " ".join(str(text).split())[:300]


def period_template():
    """Template for the weekly and monthly PDFs. Falls back to the daily one (its wording says "Daily")."""
    env = os.environ.get
    return (env("PPGMS_WHATSAPP_PERIOD_TEMPLATE") or env("PPGMS_WHATSAPP_TEMPLATE") if provider() == "meta"
            else env("PPGMS_WHATSAPP_PERIOD_CONTENT_SID") or env("PPGMS_WHATSAPP_CONTENT_SID"))


def send_text(phone, text, plain=False):
    """A short notice. With PPGMS_WHATSAPP_NOTICE_TEMPLATE (meta) or PPGMS_WHATSAPP_NOTICE_CONTENT_SID (twilio) it arrives any time;
    without, only inside the 24 hour window."""
    env, p = os.environ.get, provider()
    if not configured():
        raise SmsError("no_whatsapp_provider")
    if p == "meta":
        name = None if plain else env("PPGMS_WHATSAPP_NOTICE_TEMPLATE")  # plain: a reply inside the 24 hour window
        body = {"messaging_product": "whatsapp", "to": phone.lstrip("+")}
        if name:
            body.update({"type": "template", "template": {"name": name, "language": {"code": env("PPGMS_WHATSAPP_TEMPLATE_LANG") or "en"},
                         "components": [{"type": "body", "parameters": [{"type": "text", "text": _variable(text)}]}]}})
        else:
            body.update({"type": "text", "text": {"body": text[:1000]}})
        status, reply = _post(f"https://graph.facebook.com/v20.0/{env('PPGMS_WHATSAPP_PHONE_ID')}/messages", json.dumps(body).encode(),
                              {"Authorization": f"Bearer {env('PPGMS_WHATSAPP_TOKEN')}", "Content-Type": "application/json"})
    else:
        sid = env("TWILIO_ACCOUNT_SID")
        form = {"To": f"whatsapp:{phone}", "From": f"whatsapp:{env('PPGMS_WHATSAPP_FROM')}"}
        if env("PPGMS_WHATSAPP_NOTICE_CONTENT_SID") and not plain:
            form.update({"ContentSid": env("PPGMS_WHATSAPP_NOTICE_CONTENT_SID"), "ContentVariables": json.dumps({"1": _variable(text)})})
        else:
            form["Body"] = text[:1500]
        auth = base64.b64encode(f"{sid}:{env('TWILIO_AUTH_TOKEN')}".encode()).decode()
        status, reply = _post(f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",
                              urllib.parse.urlencode(form).encode(), {"Authorization": f"Basic {auth}"})
    if status // 100 != 2:
        raise SmsError(f"whatsapp {status}: {reply[:140]}")
    return ""


def send_document(phone, link, filename, caption, template=None):
    """Send one PDF by link. Returns a short provider reference; raises SmsError when it fails. Never logs the link."""
    env, p = os.environ.get, provider()
    if not configured():
        raise SmsError("no_whatsapp_provider")
    if not link.startswith("https://"):
        raise SmsError("public link must be https (set PPGMS_PUBLIC_URL)")
    if p == "meta":
        name = template or env("PPGMS_WHATSAPP_TEMPLATE")
        if name:
            body = {"messaging_product": "whatsapp", "to": phone.lstrip("+"), "type": "template",
                    "template": {"name": name, "language": {"code": env("PPGMS_WHATSAPP_TEMPLATE_LANG") or "en"},
                                 "components": [
                                     {"type": "header", "parameters": [{"type": "document", "document": {"link": link, "filename": filename}}]},
                                     {"type": "body", "parameters": [{"type": "text", "text": _variable(caption)}]}]}}
        else:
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
        form = {"To": f"whatsapp:{phone}", "From": f"whatsapp:{env('PPGMS_WHATSAPP_FROM')}"}
        content_sid = template or env("PPGMS_WHATSAPP_CONTENT_SID")
        if content_sid:
            form["ContentSid"] = content_sid
            form["ContentVariables"] = json.dumps({"1": _variable(caption), "2": link})
        else:
            form.update({"Body": caption[:1500], "MediaUrl": link})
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
