"""Monday to Saturday, from 8 a.m. to 6 p.m. It is edited in Django Admin."""

from datetime import time

from django.db import migrations


def create(apps, schema_editor):
    apps.get_model("appointments", "BusinessHours").objects.create(
        id=1,
        days=[1, 2, 3, 4, 5, 6],
        opens_at=time(8),
        closes_at=time(18),
        slot_minutes=30,
    )


def remove(apps, schema_editor):
    apps.get_model("appointments", "BusinessHours").objects.all().delete()


class Migration(migrations.Migration):
    dependencies = [("appointments", "0001_initial")]
    operations = [migrations.RunPython(create, remove)]
