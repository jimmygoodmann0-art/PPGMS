from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.audit.services import record
from apps.organization import ppg_structure
from apps.organization.models import OrganizationalUnit, UnitType


class Command(BaseCommand):
    help = ("Add another city's Presidential Guard with the same pattern as Garowe (city unit, escort and reserve Horin, one "
            "Koox each). Creates no people. Dry run unless --apply is given.")

    def add_arguments(self, parser):
        parser.add_argument("code", help="Short key, letters/digits only, e.g. BOSASO")
        parser.add_argument("--name-so", required=True)
        parser.add_argument("--name-en", required=True)
        parser.add_argument("--apply", action="store_true")

    def handle(self, *args, **o):
        code = o["code"].upper()
        if not code.isalnum():
            raise CommandError("code must be letters and digits only")
        with transaction.atomic():
            lines = ppg_structure.add_city(OrganizationalUnit, UnitType, code, o["name_so"], o["name_en"], dry_run=not o["apply"])
            if o["apply"] and lines and lines[0][0] != "blocked":
                record("org.ppg_city_added", entity_type="organization", metadata={"city": code, "created": [d for _, d in lines]})
        for action, detail in lines:
            self.stdout.write(f"{action}: {detail}")
        if not o["apply"] and lines:
            self.stdout.write(self.style.WARNING("Dry run only. Re-run with --apply to write."))
