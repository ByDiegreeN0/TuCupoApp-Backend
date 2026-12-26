"""Empty for now: "businesses.0002" fills it in and the next one makes it required."""

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("faq", "0001_initial"), ("businesses", "0001_initial")]

    operations = [
        migrations.AddField(
            model_name="faqitem",
            name="business",
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="faq",
                to="businesses.business",
                verbose_name="negocio",
            ),
        ),
    ]
