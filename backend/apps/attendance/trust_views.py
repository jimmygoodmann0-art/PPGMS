import hashlib
import os

from django.http import Http404, HttpResponse
from django.utils.html import escape
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts import scope
from apps.audit.services import record as audit
from apps.personnel import profile as profile_svc
from apps.personnel.models import Personnel

from . import chatroll, daily_pdf, sms, trust, whatsapp
from .models import PresenceCheck, ReportSeal


def _mine(user):
    """Personnel in units where the caller may take attendance."""
    return Personnel.objects.filter(scope.unit_scope_q(user, "attendance.record", prefix="org_unit__"))


class PresenceFlagsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({"results": [{"id": str(p.pk), "full_name": p.full_name, "service_number": p.service_number,
                                      "unit": p.org_unit.name_en, "flags": codes} for p, codes in trust.flags(_mine(request.user))]})


class CardsPdfView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        people = list(_mine(request.user).exclude(status__in=("retired", "discharged")).select_related("rank", "org_unit")
                      .order_by("org_unit__code", "service_number")[:200])
        base = daily_pdf.public_base() or request.build_absolute_uri("/").rstrip("/")
        audit("attendance.id_cards_printed", request=request, entity_type="attendance", metadata={"count": len(people)})
        resp = HttpResponse(trust.cards_pdf(people, base), content_type="application/pdf")
        resp["Content-Disposition"] = 'attachment; filename="ppg-id-cards.pdf"'
        resp["Cache-Control"] = "no-store"
        return resp


class CardView(APIView):
    """What a scanned card shows, only to a signed-in leader of that person's unit. POST records that they were seen."""
    permission_classes = [IsAuthenticated]

    def _person(self, request, token):
        p = trust.read_card(token)
        if p is None or not scope.can(request.user, "attendance.record", unit=p.org_unit):
            raise Http404
        return p

    def get(self, request, token):
        import base64
        p = self._person(request, token)
        try:
            jpeg = profile_svc.read_photo(p)
        except Exception:  # noqa: BLE001 - a missing or unreadable photo must not block verification
            jpeg = None
        audit("attendance.id_card_scanned", request=request, entity_type="personnel", entity_id=p.pk)
        last = PresenceCheck.objects.filter(personnel=p).order_by("-checked_at").first()
        return Response({"full_name": p.full_name, "service_number": p.service_number, "status": p.status,
                         "rank": p.rank.name_en if p.rank else "", "unit": p.org_unit.name_en,
                         "photo": "data:image/jpeg;base64," + base64.b64encode(jpeg).decode() if jpeg else None,
                         "last_checked": last.checked_at if last else None})

    def post(self, request, token):
        p = self._person(request, token)
        PresenceCheck.objects.create(personnel=p, checked_by_username=request.user.username)
        audit("attendance.presence_confirmed", request=request, entity_type="personnel", entity_id=p.pk)
        return Response({"confirmed": True}, status=201)


class VerifyReportView(APIView):
    """Public: the counts of a genuine report, and a check that a file is byte-for-byte the one issued. No names are stored."""
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_scope = "cron"

    def _page(self, code, message=""):
        seal = ReportSeal.objects.filter(code=code).first()
        if seal is None:
            return HttpResponse("<h1>Not a report issued by this system</h1>", status=404)
        rows = "".join(f"<tr><td>{escape(a)}</td><td><b>{escape(b)}</b></td></tr>" for a, b in seal.figures)
        return HttpResponse(
            '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
            f"<title>Report check</title><h1>Issued by PPGMS</h1>{message}<p>{escape(seal.title)}<br>{escape(seal.unit_name)}<br>"
            f"Issued {seal.created_at:%d %B %Y %H:%M} UTC</p><table>{rows}</table><p>Compare these figures with your copy. To check the"
            ' whole file, including names, choose it here:</p><form method="post" enctype="multipart/form-data">'
            '<input type="file" name="file" accept="application/pdf" required> <button>Check file</button></form>')

    def get(self, request, code):
        return self._page(code)

    def post(self, request, code):
        f = request.FILES.get("file")
        seal = ReportSeal.objects.filter(code=code).first()
        same = bool(seal and f and f.size <= 3_000_000 and hashlib.sha256(f.read()).hexdigest() == seal.sha256)
        return self._page(code, "<h2>The file is genuine and unchanged.</h2>" if same
                          else "<h2>WARNING: this file does NOT match the issued report.</h2>")


class WhatsAppWebhookView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = []

    def get(self, request):
        token = os.environ.get("PPGMS_WHATSAPP_VERIFY_TOKEN", "")
        q = request.query_params
        if token and q.get("hub.mode") == "subscribe" and q.get("hub.verify_token") == token:
            return HttpResponse(q.get("hub.challenge", ""), content_type="text/plain")
        raise Http404

    def post(self, request):
        body = request.body
        if not chatroll.signature_ok(body, request.headers.get("X-Hub-Signature-256", "")):
            raise Http404
        import json
        for entry in json.loads(body or b"{}").get("entry", []):
            for change in entry.get("changes", []):
                for m in change.get("value", {}).get("messages", []):
                    if m.get("type") != "text":
                        continue
                    phone = sms.normalize_phone("+" + str(m.get("from", "")))
                    reply = chatroll.handle(phone, m["text"]["body"][:1000]) if phone else None
                    if reply:
                        try:
                            whatsapp.send_text(phone, reply, plain=True)
                        except sms.SmsError:
                            pass  # the roll call itself is already handled; the sender can ask again
        return Response({"ok": True})
