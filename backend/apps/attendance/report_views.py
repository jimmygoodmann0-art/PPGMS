import hmac
import os
from datetime import date, timedelta

from django.http import Http404, HttpResponse
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from . import daily_pdf, daily_report, fines, notices, period_reports, sms, whatsapp


def _check_token(request):
    token = os.environ.get("PPGMS_CRON_TOKEN", "")
    given = request.headers.get("X-Cron-Token", "")
    if len(token) < 24 or not hmac.compare_digest(given.encode(), token.encode()):
        raise Http404  # indistinguishable from "no such page" for anyone without the token


class AttendanceReportRunView(APIView):
    """Called by the scheduler (a GitHub Actions cron, or any cron service) twice a day.

    POST {"session": "morning" | "afternoon", "date": "YYYY-MM-DD" (optional, default today in Garowe), "dry_run": true (optional)}
    with header X-Cron-Token = PPGMS_CRON_TOKEN. 404 unless that token (24+ characters) is set on the server and matches.
    GET shows what would happen (provider ready?, fine rule, who the recipients are) without sending anything.
    """

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_scope = "cron"

    def get(self, request):
        _check_token(request)
        people = []
        for unit in daily_report.report_units():
            for person, label in daily_report.recipients_for(unit):
                people.append({"unit": unit.code, "role": label, "name": person.full_name,
                               "phone": sms.mask(sms.normalize_phone(person.phone)) or "NO VALID NUMBER"})
            if not daily_report.recipients_for(unit):
                people.append({"unit": unit.code, "role": "", "name": "", "phone": "NO RECIPIENT WITH A PHONE NUMBER"})
        start = fines.fines_start()
        return Response({
            "today": daily_report.local_now().date().isoformat(),
            "sms_provider": sms.provider() or "none", "sms_ready": sms.configured(),
            "whatsapp_provider": whatsapp.provider() or "none", "whatsapp_ready": whatsapp.configured(), "whatsapp_template": whatsapp.uses_template(),
            "public_url_set": bool(daily_pdf.public_base()),
            "fines": {"enabled": fines.enabled(), "amount_usd": str(fines.fine_amount()),
                      "excused_reasons": sorted(fines.excused_reasons()), "starts": start.isoformat() if start else "with the first afternoon report"},
            "recipients": people})

    def post(self, request):
        _check_token(request)
        data = request.data if hasattr(request.data, "get") else {}
        session = str(data.get("session", "")).lower()
        jobs = daily_report.SESSIONS + ("reminder", "roster") + period_reports.KINDS
        if session not in jobs:
            return Response({"code": "session_invalid", "detail": "session must be one of: " + ", ".join(jobs) + "."}, status=400)
        day = None
        if data.get("date"):
            try:
                day = date.fromisoformat(str(data["date"]))
            except ValueError:
                return Response({"code": "date_invalid", "detail": "date must be YYYY-MM-DD."}, status=400)
            if day > daily_report.local_now().date():
                return Response({"code": "future_date", "detail": "date cannot be in the future."}, status=400)
        dry = bool(data.get("dry_run"))
        today = daily_report.local_now().date()
        if session == "roster":
            results = notices.duty_roster(day or today + timedelta(days=1), dry_run=dry)
        elif session == "reminder":
            results = notices.reminder(day or today, dry_run=dry)
        elif session in period_reports.KINDS:
            results = period_reports.run(session, day=day, dry_run=dry)
        else:
            results = daily_report.run(session, day=day, dry_run=dry)
            if session == "morning":
                results += notices.leave_alerts(day or today, dry_run=dry)
        alerted = False if dry else notices.alert_operator(results)
        return Response({"session": session, "results": results, "problems": 0 if dry else len(notices.problems(results)),
                         "alert_sent": alerted})


def _pdf_response(session, day, unit_code="PPG"):
    unit = daily_report.report_unit_by_code(unit_code)
    if unit is None:
        raise Http404
    pdf = daily_pdf.build(session, day, unit)
    resp = HttpResponse(pdf, content_type="application/pdf")
    resp["Content-Disposition"] = f'inline; filename="{daily_pdf.filename(day, session, unit.code)}"'
    resp["Cache-Control"] = "no-store"
    resp["X-Robots-Tag"] = "noindex"
    return resp


class AttendancePdfLinkView(APIView):
    """The signed link the WhatsApp provider fetches. Valid for 48 hours, readable only with the unguessable token in the address."""

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_scope = "cron"

    def get(self, request, token):
        parsed = daily_pdf.read_token(token)
        if parsed is None:
            raise Http404
        return _pdf_response(*parsed)


class AttendancePdfPreviewView(APIView):
    """For the operator: GET ?session=morning&date=YYYY-MM-DD&unit=PPG-HORIN-ESCORT with the X-Cron-Token header returns the PDF
    (date defaults to today, unit to the whole Guard)."""

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_scope = "cron"

    def get(self, request):
        _check_token(request)
        session = str(request.query_params.get("session", "afternoon")).lower()
        if session not in daily_report.SESSIONS + period_reports.KINDS:
            raise Http404
        try:
            day = date.fromisoformat(request.query_params["date"]) if request.query_params.get("date") else daily_report.local_now().date()
        except ValueError:
            raise Http404
        return _pdf_response(session, day, str(request.query_params.get("unit", "PPG")).upper())
