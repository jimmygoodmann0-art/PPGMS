"""First-run setup: create the first administrator from the browser.

Safe by construction, because /setup is reachable by anyone who can reach the site:
  * it does nothing unless the operator set PPGMS_SETUP_TOKEN (16+ characters) in the server environment;
  * the person must type that token, so only someone with access to the server settings can use it;
  * it closes for good as soon as one active super_admin / hq_admin exists;
  * it is rate-limited, audited, and the password must pass the normal strength rules.
"""
import os
import secrets

from django.db import transaction
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.services import record
from apps.organization.models import OrganizationalUnit

from .models import Role, RoleAssignment, User
from .serializers import check_password_strength
from .services import USERNAME_PATTERN
from .views import enforce_csrf, error

ADMIN_ROLES = ("super_admin", "hq_admin")
MIN_TOKEN_LENGTH = 16


def _token() -> str:
    return os.environ.get("PPGMS_SETUP_TOKEN", "")


def setup_state() -> str:
    """disabled (no token configured) | initialising (reference data not loaded yet) | closed (an admin exists) | open."""
    if len(_token()) < MIN_TOKEN_LENGTH:
        return "disabled"
    if not OrganizationalUnit.objects.filter(level="headquarters").exists() or not Role.objects.filter(code="super_admin").exists():
        return "initialising"
    if RoleAssignment.objects.effective().filter(role__code__in=ADMIN_ROLES).exists():
        return "closed"
    return "open"


class SetupStatusView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "setup"

    def get(self, request):
        return Response({"state": setup_state()})


class SetupAdminView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "setup"

    def post(self, request):
        enforce_csrf(request)
        if setup_state() != "open":
            return error("setup_unavailable", "Setup is not available.", status.HTTP_404_NOT_FOUND)
        data = request.data if isinstance(request.data, dict) else {}
        supplied = str(data.get("token", ""))
        if not secrets.compare_digest(supplied.encode(), _token().encode()):
            record("setup.admin_create", request=request, outcome="denied", metadata={"reason": "bad_token"})
            return error("invalid_setup_token", "The setup token is not correct.", status.HTTP_403_FORBIDDEN)

        username = str(data.get("username", "")).strip().lower()
        full_name = " ".join(str(data.get("full_name", "")).split())
        password = str(data.get("password", ""))
        if not USERNAME_PATTERN.match(username):
            return error("invalid_username", "Username: 3-64 characters, lowercase letters, digits, dot, dash or underscore.", 400)
        if not full_name or len(full_name) > 150:
            return error("invalid_name", "Enter the administrator's full name (up to 150 characters).", 400)
        if password.lower() == username:
            return error("weak_password", "The password must not be the same as the username.", 400)
        try:
            check_password_strength(password)
        except Exception as exc:  # DRF ValidationError carrying the Django validator messages
            detail = getattr(exc, "detail", None)
            msgs = [str(m) for m in detail] if isinstance(detail, list) else [str(exc)]
            return error("weak_password", " ".join(msgs), 400)

        with transaction.atomic():
            role = Role.objects.select_for_update().get(code="super_admin")  # serialises two people racing to set up
            if setup_state() != "open":
                return error("setup_unavailable", "Setup is not available.", status.HTTP_404_NOT_FOUND)
            if User.objects.filter(username=username).exists():
                return error("username_taken", "That username already exists. Choose another.", status.HTTP_409_CONFLICT)
            hq = OrganizationalUnit.objects.filter(level="headquarters").first()
            # The person just chose this password themselves, so it is not a temporary one. An authenticator app is still
            # required at first sign-in because this is a privileged role.
            user = User.objects.create_user(username, password=password, full_name=full_name, must_change_password=False)
            RoleAssignment.objects.create(user=user, role=role, org_unit=hq)
            record("setup.admin_create", request=request, actor=user, outcome="success", entity_type="user", entity_id=user.pk,
                   metadata={"via": "setup_page"})
        return Response({"username": username}, status=status.HTTP_201_CREATED)
