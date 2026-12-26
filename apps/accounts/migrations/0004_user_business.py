import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("accounts", "0003_unaccent_extension"), ("businesses", "0001_initial")]

    operations = [
        migrations.AddField(
            model_name="user",
            name="business",
            field=models.ForeignKey(
                blank=True,
                help_text="Vacío solo en las cuentas que administran la plataforma: no entran a la app.",
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="accounts",
                to="businesses.business",
                verbose_name="negocio",
            ),
        ),
        migrations.AlterField(
            model_name="user",
            name="is_staff",
            field=models.BooleanField(
                default=False,
                help_text="Allí se ven todos los negocios.",
                verbose_name="entra a Django Admin",
            ),
        ),
    ]
