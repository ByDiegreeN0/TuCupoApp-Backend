import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("faq", "0002_faqitem_business"), ("businesses", "0002_existing_data")]

    operations = [
        migrations.AlterField(
            model_name="faqitem",
            name="business",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="faq",
                to="businesses.business",
                verbose_name="negocio",
            ),
        ),
    ]
