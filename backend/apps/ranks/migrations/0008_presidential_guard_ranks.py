from django.db import migrations
from django.utils import timezone

from apps.ranks.catalogue import apply_ppg_ranks, restore_legacy_ranks


def forward(apps, schema_editor):
    Branch = apps.get_model("organization", "ServiceBranch")
    branch = Branch.objects.filter(code="PPG").first()  # internal key of the single service branch
    if branch is None:  # fresh install: `seed_reference_data` creates the branch and then the same catalogue
        return
    apply_ppg_ranks(apps.get_model("ranks", "Rank"), apps.get_model("personnel", "Personnel"), branch, timezone.now())


def backward(apps, schema_editor):
    Branch = apps.get_model("organization", "ServiceBranch")
    branch = Branch.objects.filter(code="PPG").first()
    if branch is not None:
        restore_legacy_ranks(apps.get_model("ranks", "Rank"), branch)


class Migration(migrations.Migration):
    """Installs the 14 Presidential Guard ranks and retires (never deletes) the legacy Guard list.

    Safe to repeat: ranks are get_or_create by (branch, code). Reversible: the legacy ranks are reactivated and the
    PPG ranks are deactivated, so no personnel row is ever orphaned in either direction. Run inside the migration's
    transaction on PostgreSQL."""

    dependencies = [("ranks", "0007_rank_abbreviation"), ("personnel", "0001_initial"), ("organization", "0016_rename_branch_code_to_ppg")]
    operations = [migrations.RunPython(forward, backward)]
