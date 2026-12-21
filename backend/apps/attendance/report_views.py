import hmac
import os
from datetime import date

from django.http import Http404
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from . import daily_report, fines, sms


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
            "fines": {"enabled": fines.enabled(), "amount_usd": str(fines.fine_amount()),
                      "excused_reasons": sorted(fines.excused_reasons()), "starts": start.isoformat() if start else "with the first afternoon report"},
            "recipients": people})

    def post(self, request):
        _check_token(request)
        data = request.data if hasattr(request.data, "get") else {}
        session = str(data.get("session", "")).lower()
        if session not in daily_report.SESSIONS:
            return Response({"code": "session_invalid", "detail": "session must be morning or afternoon."}, status=400)
        day = None
        if data.get("date"):
            try:
                day = date.fromisoformat(str(data["date"]))
            except ValueError:
                return Response({"code": "date_invalid", "detail": "date must be YYYY-MM-DD."}, status=400)
            if day > daily_report.local_now().date():
                return Response({"code": "future_date", "detail": "date cannot be in the future."}, status=400)
        results = daily_report.run(session, day=day, dry_run=bool(data.get("dry_run")))
        return Response({"session": session, "results": results})
