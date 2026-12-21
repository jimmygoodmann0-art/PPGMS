"""Sending one SMS. The system has no SMS service of its own: the institution picks a provider and gives the server its credentials.

PPGMS_SMS_PROVIDER selects it (empty = nothing is sent; reports are still prepared and recorded as "skipped"):

  twilio          TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN and either TWILIO_FROM (a number or alphanumeric sender) or
                  TWILIO_MESSAGING_SERVICE_SID
  africastalking  AT_USERNAME, AT_API_KEY, optional AT_SENDER_ID; AT_SANDBOX=1 uses their test environment
  http            Any gateway you can call over HTTPS (a local operator's bulk-SMS API, an Android gateway app, a small relay):
                  PPGMS_SMS_HTTP_URL, optional PPGMS_SMS_HTTP_TOKEN (sent as "Authorization: Bearer ..."). The server POSTs JSON
                  {"to": "+252...", "message": "..."} and treats any 2xx answer as sent.

Whether a provider can reach a given Somali network is for the institution to confirm with that provider: test with one number first.
"""
import base64
import json
import os
import re
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

TIMEOUT = 25
PHONE_OK = re.compile(r"^\+[1-9][0-9]{7,14}$")


class SmsError(Exception):
    pass


def provider():
    return os.environ.get("PPGMS_SMS_PROVIDER", "").strip().lower()


def configured():
    p = provider()
    env = os.environ.get
    if p == "twilio":
        return bool(env("TWILIO_ACCOUNT_SID") and env("TWILIO_AUTH_TOKEN") and (env("TWILIO_FROM") or env("TWILIO_MESSAGING_SERVICE_SID")))
    if p == "africastalking":
        return bool(env("AT_USERNAME") and env("AT_API_KEY"))
    if p == "http":
        return bool(env("PPGMS_SMS_HTTP_URL"))
    return False


def normalize_phone(raw):
    """'+252 90 801 4107' -> '+252908014107'. A bare 9-digit Somali number gets +252; anything else unclear returns ''."""
    s = re.sub(r"[ ()\-.]", "", raw or "")
    if s.startswith("00"):
        s = "+" + s[2:]
    elif not s.startswith("+") and s.isdigit() and len(s) == 9:
        s = "+252" + s
    return s if PHONE_OK.match(s) else ""


def mask(phone):
    return f"{phone[:4]}{'•' * max(0, len(phone) - 6)}{phone[-2:]}" if phone else ""


def gsm_safe(text):
    """Plain letters only, so a message stays in the cheap 160-character SMS alphabet."""
    folded = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^\x20-\x7e\n]", "", folded)


def segments(text):
    n = len(text)
    return 1 if n <= 160 else -(-n // 153)


def _post(url, data, headers):
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - the URL comes from operator-set settings
            return resp.status, resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", "replace")
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise SmsError(f"network: {exc}"[:200])


def send_sms(phone, text):
    """Send one message. Returns a short provider reference on success; raises SmsError otherwise. Never logs the message."""
    env = os.environ.get
    p = provider()
    if not configured():
        raise SmsError("no_provider")
    if p == "twilio":
        sid = env("TWILIO_ACCOUNT_SID")
        form = {"To": phone, "Body": text}
        if env("TWILIO_MESSAGING_SERVICE_SID"):
            form["MessagingServiceSid"] = env("TWILIO_MESSAGING_SERVICE_SID")
        else:
            form["From"] = env("TWILIO_FROM")
        auth = base64.b64encode(f"{sid}:{env('TWILIO_AUTH_TOKEN')}".encode()).decode()
        status, body = _post(f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",
                             urllib.parse.urlencode(form).encode(), {"Authorization": f"Basic {auth}"})
        if status // 100 != 2:
            raise SmsError(f"twilio {status}: {body[:120]}")
        try:
            return json.loads(body).get("sid", "")[:40]
        except ValueError:
            return ""
    if p == "africastalking":
        host = "api.sandbox.africastalking.com" if env("AT_SANDBOX") == "1" else "api.africastalking.com"
        form = {"username": env("AT_USERNAME"), "to": phone, "message": text}
        if env("AT_SENDER_ID"):
            form["from"] = env("AT_SENDER_ID")
        status, body = _post(f"https://{host}/version1/messaging", urllib.parse.urlencode(form).encode(),
                             {"apiKey": env("AT_API_KEY"), "Accept": "application/json",
                              "Content-Type": "application/x-www-form-urlencoded"})
        if status // 100 != 2:
            raise SmsError(f"africastalking {status}: {body[:120]}")
        try:
            rec = json.loads(body)["SMSMessageData"]["Recipients"][0]
        except (ValueError, KeyError, IndexError):
            raise SmsError("africastalking: unreadable answer")
        if rec.get("status") != "Success":
            raise SmsError(f"africastalking: {rec.get('status', 'failed')}"[:120])
        return str(rec.get("messageId", ""))[:40]
    if p == "http":
        url = env("PPGMS_SMS_HTTP_URL")
        if not url.startswith("https://") and not url.startswith("http://localhost"):
            raise SmsError("http gateway must use https")
        headers = {"Content-Type": "application/json"}
        if env("PPGMS_SMS_HTTP_TOKEN"):
            headers["Authorization"] = f"Bearer {env('PPGMS_SMS_HTTP_TOKEN')}"
        status, body = _post(url, json.dumps({"to": phone, "message": text}).encode(), headers)
        if status // 100 != 2:
            raise SmsError(f"gateway {status}: {body[:120]}")
        return ""
    raise SmsError("unknown_provider")
