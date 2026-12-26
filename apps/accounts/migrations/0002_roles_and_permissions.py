"""The roles and permissions the app knows. Nothing can be authorized without them."""

from django.db import migrations

# In the order the app lists them.
PERMISSIONS = [
    "dashboard.read",
    "clients.read",
    "services.read",
    "services.write",
    "appointments.read",
    "appointments.write",
    "appointments.own.read",
    "appointments.own.create",
    "appointments.own.cancel",
    "account.read",
    "account.write",
    "faq.read",
]
ROLES = {
    "ADMIN": (
        "Administración",
        [
            "dashboard.read",
            "clients.read",
            "services.read",
            "services.write",
            "appointments.read",
            "appointments.write",
            "account.read",
            "account.write",
        ],
    ),
    "CLIENT": (
        "Cliente",
        [
            "services.read",
            "appointments.own.read",
            "appointments.own.create",
            "appointments.own.cancel",
            "account.read",
            "account.write",
            "faq.read",
        ],
    ),
}


def create(apps, schema_editor):
    Permission = apps.get_model("accounts", "Permission")
    Role = apps.get_model("accounts", "Role")
    for code in PERMISSIONS:
        Permission.objects.create(code=code)
    for code, (name, permissions) in ROLES.items():
        role = Role.objects.create(code=code, name=name)
        role.permissions.set(Permission.objects.filter(code__in=permissions))


def remove(apps, schema_editor):
    apps.get_model("accounts", "Role").objects.filter(code__in=ROLES).delete()
    apps.get_model("accounts", "Permission").objects.filter(code__in=PERMISSIONS).delete()


class Migration(migrations.Migration):
    dependencies = [("accounts", "0001_initial")]
    operations = [migrations.RunPython(create, remove)]
