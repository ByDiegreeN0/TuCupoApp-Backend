import datetime
import uuid

import django.contrib.postgres.fields
import django.core.validators
import django.utils.timezone
from django.db import migrations, models

import apps.businesses.models
import apps.images.validators


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="Business",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                (
                    "code",
                    models.CharField(
                        help_text="Lo escriben los clientes al registrarse. Por ejemplo, SPA-ROSA.",
                        max_length=20,
                        unique=True,
                        validators=[
                            django.core.validators.RegexValidator(
                                "^[A-Z0-9]+(-[A-Z0-9]+)*\\Z",
                                "Usa letras sin tilde, números y guiones.",
                            )
                        ],
                        verbose_name="código",
                    ),
                ),
                ("name", models.CharField(max_length=60, verbose_name="nombre")),
                ("tagline", models.CharField(blank=True, max_length=80, verbose_name="lema")),
                (
                    "logo",
                    models.CharField(
                        blank=True,
                        help_text="Imagen guardada o dirección web.",
                        max_length=500,
                        validators=[apps.images.validators.validate_reference],
                        verbose_name="logo",
                    ),
                ),
                (
                    "mode",
                    models.CharField(
                        choices=[("LIGHT", "Claro"), ("DARK", "Oscuro")],
                        default="LIGHT",
                        max_length=5,
                        verbose_name="fondo",
                    ),
                ),
                (
                    "primary",
                    models.CharField(
                        help_text="El de los botones. La app calcula los demás a partir de este.",
                        max_length=7,
                        validators=[
                            django.core.validators.RegexValidator(
                                "^#[0-9a-f]{6}\\Z", "Usa un color como #db2777."
                            )
                        ],
                        verbose_name="color principal",
                    ),
                ),
                (
                    "days",
                    django.contrib.postgres.fields.ArrayField(
                        base_field=models.PositiveSmallIntegerField(),
                        default=apps.businesses.models.monday_to_saturday,
                        size=None,
                        verbose_name="días de atención",
                    ),
                ),
                ("opens_at", models.TimeField(default=datetime.time(8, 0), verbose_name="abre")),
                (
                    "closes_at",
                    models.TimeField(default=datetime.time(18, 0), verbose_name="cierra"),
                ),
                (
                    "slot_minutes",
                    models.PositiveSmallIntegerField(
                        default=30,
                        help_text="Cada cuánto se ofrece una hora de inicio.",
                        verbose_name="minutos entre horas",
                    ),
                ),
                (
                    "max_booking_days",
                    models.PositiveSmallIntegerField(
                        default=90,
                        help_text="Hasta cuántos días después de hoy se puede agendar.",
                        verbose_name="días de anticipación",
                    ),
                ),
                (
                    "created_at",
                    models.DateTimeField(
                        default=django.utils.timezone.now, editable=False, verbose_name="creación"
                    ),
                ),
            ],
            options={
                "verbose_name": "negocio",
                "ordering": ("name", "id"),
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(("code__regex", "^[A-Z0-9]+(-[A-Z0-9]+)*$")),
                        name="business_code_valid",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("primary__regex", "^#[0-9a-f]{6}$")),
                        name="business_primary_valid",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("closes_at__gt", models.F("opens_at"))),
                        name="business_opens_before_closing",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("slot_minutes__gt", 0)),
                        name="business_slot_positive",
                    ),
                ],
            },
        ),
    ]
