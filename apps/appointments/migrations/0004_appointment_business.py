"""Empty for now: "businesses.0002" fills it in and the next one makes it required."""

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("appointments", "0003_max_booking_days"), ("businesses", "0001_initial")]

    operations = [
        migrations.AddField(
            model_name="appointment",
            name="business",
            field=models.ForeignKey(
                db_index=False,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="appointments",
                to="businesses.business",
                verbose_name="negocio",
            ),
        ),
    ]
