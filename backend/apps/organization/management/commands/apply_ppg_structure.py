from django.core.management.base import BaseCommand
from django.db import transaction

from apps.audit.services import record
from apps.organization import ppg_structure
from apps.organization.models import OrganizationalUnit, ServiceBranch, UnitType
from apps.personnel.models import AppointmentType


class Command(BaseCommand):
    help = ("Apply the confirmed Puntland Presidential Guard structure: the Guard command, its two Horin (escort and reserve), and the two "
            "leadership office types (commander, deputy commander). Creates no people and no appointments. Dry run by "
            "default; pass --apply to write. Idempotent.")

    def add_arguments(self, parser):
        parser.add_argument("--apply", action="store_true", help="Write the changes (default is a dry run).")

    def handle(self, *args, **opts):
        apply = opts["apply"]
        with transaction.atomic():
            lines = ppg_structure.apply(OrganizationalUnit, UnitType, ServiceBranch, AppointmentType, dry_run=not apply)
            if apply and any(a != "blocked" for a, _ in lines):
                record("org.ppg_structure_applied", entity_type="organization",
                       metadata={"actions": [f"{a}: {d}" for a, d in lines][:50]})
        for action, detail in lines:
            self.stdout.write(f"{'APPLIED' if apply and action != 'blocked' else 'WOULD' if not apply else 'NOTE'} {action}: {detail}")
        if not lines:
            self.stdout.write("Presidential Guard structure already matches. Nothing to do.")
        elif not apply:
            self.stdout.write(self.style.WARNING("Dry run only. Re-run with --apply to write these changes."))
