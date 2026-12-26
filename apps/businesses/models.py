"""A business: its brand and its hours. Everything else belongs to one."""

import uuid
from datetime import time

from django.contrib.postgres.fields import ArrayField
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.db.models import F, Q
from django.utils import timezone

from apps.businesses.colors import COLOR_FORMAT, readable_on, stands_out
from apps.images.validators import validate_reference

CODE_FORMAT = r"[A-Z0-9]+(-[A-Z0-9]+)*"


class Mode(models.TextChoices):
    LIGHT = "LIGHT", "Claro"
    DARK = "DARK", "Oscuro"


def monday_to_saturday() -> list[int]:
    return [1, 2, 3, 4, 5, 6]


def normalize_code(code: str) -> str:
    """However it was typed."""
    return code.strip().upper()


class Business(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(
        "código",
        max_length=20,
        unique=True,
        validators=[
            RegexValidator(rf"^{CODE_FORMAT}\Z", "Usa letras sin tilde, números y guiones.")
        ],
        help_text="Lo escriben los clientes al registrarse. Por ejemplo, SPA-ROSA.",
    )
    name = models.CharField("nombre", max_length=60)
    tagline = models.CharField("lema", max_length=80, blank=True)
    logo = models.CharField(
        "logo",
        max_length=500,
        blank=True,
        validators=[validate_reference],
        help_text="Imagen guardada o dirección web.",
    )

    mode = models.CharField("fondo", max_length=5, choices=Mode.choices, default=Mode.LIGHT)
    primary = models.CharField(
        "color principal",
        max_length=7,
        validators=[RegexValidator(rf"^{COLOR_FORMAT.pattern}\Z", "Usa un color como #db2777.")],
        help_text="El de los botones. La app calcula los demás a partir de este.",
    )

    # 0 = Sunday … 6 = Saturday, like the app. Not like Python.
    days = ArrayField(
        models.PositiveSmallIntegerField(),
        verbose_name="días de atención",
        default=monday_to_saturday,
    )
    opens_at = models.TimeField("abre", default=time(8))
    closes_at = models.TimeField("cierra", default=time(18))
    slot_minutes = models.PositiveSmallIntegerField(
        "minutos entre horas", default=30, help_text="Cada cuánto se ofrece una hora de inicio."
    )
    max_booking_days = models.PositiveSmallIntegerField(
        "días de anticipación",
        default=90,
        help_text="Hasta cuántos días después de hoy se puede agendar.",
    )
    created_at = models.DateTimeField("creación", default=timezone.now, editable=False)

    class Meta:
        verbose_name = "negocio"
        ordering = ("name", "id")
        constraints = (
            models.CheckConstraint(
                condition=Q(code__regex=rf"^{CODE_FORMAT}$"), name="business_code_valid"
            ),
            models.CheckConstraint(
                condition=Q(primary__regex=rf"^{COLOR_FORMAT.pattern}$"),
                name="business_primary_valid",
            ),
            models.CheckConstraint(
                condition=Q(closes_at__gt=F("opens_at")), name="business_opens_before_closing"
            ),
            models.CheckConstraint(condition=Q(slot_minutes__gt=0), name="business_slot_positive"),
        )

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        self.code = normalize_code(self.code)
        self.primary = self.primary.lower()
        super().save(*args, **kwargs)

    def clean(self):
        errors = {}
        for field in ("opens_at", "closes_at"):
            value = getattr(self, field)
            # The app shows and books whole minutes.
            if value and (value.second or value.microsecond):
                errors[field] = "Escribe solo horas y minutos."
        if self.opens_at and self.closes_at and self.closes_at <= self.opens_at:
            errors["closes_at"] = "Debe ser después de la hora de apertura."
        if (
            self.mode in Mode.values
            and COLOR_FORMAT.fullmatch(self.primary)
            and not stands_out(self.primary, self.mode)
        ):
            needed = "más oscuro" if self.mode == Mode.LIGHT else "más claro"
            errors["primary"] = f"No se distingue del fondo. Elige un tono {needed}."
        if errors:
            raise ValidationError(errors)

    @property
    def on_primary(self) -> str:
        return readable_on(self.primary)
