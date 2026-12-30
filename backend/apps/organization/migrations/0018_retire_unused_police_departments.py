from django.db import migrations

# Added by 0014 for police stations, before this system was adapted for the Presidential Guard. "Operations" from the same list is kept:
# the Guard uses it. The names are the ones 0014 gave; a department an administrator has renamed has a new purpose and is left alone.
POLICE_DEPARTMENTS = {"INVESTIGATION": "Investigation (CID)", "CUSTODY": "Custody and Jail", "COMMUNITY": "Community Policing"}


def retire_unused(apps, schema_editor):
    """Hides each of them unless a person, a leadership post or a unit uses it. Nothing is deleted: an administrator can bring one back
    under Structure settings, and this runs only once, so it stays back."""
    Department = apps.get_model("organization", "Department")
    UnitDepartment = apps.get_model("organization", "UnitDepartment")
    Personnel = apps.get_model("personnel", "Personnel")
    CommandAppointment = apps.get_model("personnel", "CommandAppointment")
    for code, name in POLICE_DEPARTMENTS.items():
        dept = Department.objects.filter(code=code, name_en=name, active=True).first()
        if dept is None:
            continue
        used = (Personnel.objects.filter(department_id=dept.pk).exists()
                or CommandAppointment.objects.filter(department_id=dept.pk).exists()
                or UnitDepartment.objects.filter(department_id=dept.pk, active=True).exists())
        if not used:
            Department.objects.filter(pk=dept.pk).update(active=False, version=dept.version + 1)


class Migration(migrations.Migration):
    dependencies = [
        ("organization", "0017_alter_unittype_formation_role"),
        ("personnel", "0011_department_and_appointment_roles"),
    ]
    operations = [migrations.RunPython(retire_unused, migrations.RunPython.noop)]
