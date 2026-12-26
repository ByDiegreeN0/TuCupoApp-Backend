"""The appointments of two businesses no longer compete for the same time."""

import django.contrib.postgres.constraints
import django.db.models.deletion
from django.contrib.postgres.operations import BtreeGistExtension
from django.db import migrations, models

import apps.appointments.models


class Migration(migrations.Migration):
    dependencies = [
        ("appointments", "0004_appointment_business"),
        ("businesses", "0002_existing_data"),
    ]

    operations = [
        # Lets a constraint compare ids and time ranges together.
        BtreeGistExtension(),
        migrations.AlterField(
            model_name="appointment",
            name="business",
            field=models.ForeignKey(
                db_index=False,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="appointments",
                to="businesses.business",
                verbose_name="negocio",
            ),
        ),
        migrations.RemoveIndex(model_name="appointment", name="appointment_start"),
        migrations.AddIndex(
            model_name="appointment",
            index=models.Index(fields=["business", "start"], name="appointment_business_start"),
        ),
        migrations.RemoveConstraint(model_name="appointment", name="appointment_no_overlap"),
        migrations.AddConstraint(
            model_name="appointment",
            constraint=django.contrib.postgres.constraints.ExclusionConstraint(
                condition=models.Q(("status", "CANCELED"), _negated=True),
                expressions=[
                    ("business", "="),
                    (apps.appointments.models.TimeRange("start", "end", models.Value("[)")), "&&"),
                ],
                name="appointment_no_overlap",
            ),
        ),
        migrations.DeleteModel(name="BusinessHours"),
    ]
