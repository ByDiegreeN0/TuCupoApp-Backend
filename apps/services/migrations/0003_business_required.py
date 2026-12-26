import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("services", "0002_service_business"), ("businesses", "0002_existing_data")]

    operations = [
        migrations.AlterField(
            model_name="service",
            name="business",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="services",
                to="businesses.business",
                verbose_name="negocio",
            ),
        ),
    ]
