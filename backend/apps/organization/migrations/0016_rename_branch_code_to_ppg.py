from django.db import migrations

OLD_CODE, NEW_CODE = "ARMY", "PPG"
# The defaults that older databases were created with; only a branch still carrying them is given the Presidential Guard names.
OLD_DEFAULT_NAMES = ("Army", "Ciidanka Dhulka")


def forward(apps, schema_editor):
    Branch = apps.get_model("organization", "ServiceBranch")
    old = Branch.objects.filter(code=OLD_CODE).first()
    if old is None or Branch.objects.filter(code=NEW_CODE).exists():
        return  # fresh database, or already renamed
    names = {}
    if (old.name_en, old.name_so) == OLD_DEFAULT_NAMES:
        names = {"name_en": "Puntland Presidential Guard", "name_so": "Ciidanka Madaxtooyada Puntland"}
    Branch.objects.filter(pk=old.pk).update(code=NEW_CODE, **names)


def backward(apps, schema_editor):
    Branch = apps.get_model("organization", "ServiceBranch")
    new = Branch.objects.filter(code=NEW_CODE).first()
    if new is not None and not Branch.objects.filter(code=OLD_CODE).exists():
        Branch.objects.filter(pk=new.pk).update(code=OLD_CODE)  # display names are left as they are


class Migration(migrations.Migration):
    """Renames the single service-branch key from the old value to PPG on databases created before the rename. A no-op on a
    fresh database. Names are replaced only when they are still the original defaults. Reversible (key only)."""

    dependencies = [("organization", "0015_remove_stray_draft_structure_change")]
    operations = [migrations.RunPython(forward, backward)]
