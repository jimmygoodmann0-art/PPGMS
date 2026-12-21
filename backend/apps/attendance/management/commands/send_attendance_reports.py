from datetime import date

from django.core.management.base import BaseCommand, CommandError

from apps.attendance import daily_report


class Command(BaseCommand):
    help = "Send the morning or afternoon attendance report by SMS to the Horin leaders and the PPG commander (see apps/attendance/daily_report.py)."

    def add_arguments(self, parser):
        parser.add_argument("session", choices=daily_report.SESSIONS)
        parser.add_argument("--date", help="YYYY-MM-DD (default: today in Garowe)")
        parser.add_argument("--dry-run", action="store_true", help="show the messages without sending or recording anything")

    def handle(self, *args, **opts):
        try:
            day = date.fromisoformat(opts["date"]) if opts["date"] else None
        except ValueError:
            raise CommandError("--date must be YYYY-MM-DD")
        for r in daily_report.run(opts["session"], day=day, dry_run=opts["dry_run"]):
            self.stdout.write(f"{r['unit']:26} {r['recipient']:40} {r['status']} {r.get('detail', '')}")
            if r.get("body"):
                self.stdout.write("    " + r["body"].replace("\n", "\n    "))
