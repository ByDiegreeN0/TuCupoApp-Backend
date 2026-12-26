"""The agenda: business hours, appointments and their history."""

import uuid

from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import ArrayField, DateTimeRangeField, RangeOperators
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Func, Q, Value
from django.utils import timezone

from apps.accounts.models import User
from apps.services.models import Service


class Status(models.TextChoices):
    PENDING = "PENDING", "Pendiente"
    COMPLETED = "COMPLETED", "Completada"
    CANCELED = "CANCELED", "Cancelada"


class Action(models.TextChoices):
    CREATED = "CREATED", "Creada"
    EDITED = "EDITED", "Editada"
    COMPLETED = "COMPLETED", "Completada"
    CANCELED = "CANCELED", "Cancelada"


class BusinessHours(models.Model):
    """A single row, created by a migration and edited in Django Admin."""

    ONLY = 1

    id = models.PositiveSmallIntegerField(primary_key=True, default=ONLY, editable=False)
    # 0 = Sunday … 6 = Saturday, like the app. Not like Python.
    days = ArrayField(models.PositiveSmallIntegerField(), verbose_name="días de atención")
    opens_at = models.TimeField("abre")
    closes_at = models.TimeField("cierra")
    slot_minutes = models.PositiveSmallIntegerField(
        "minutos entre horas", help_text="Cada cuánto se ofrece una hora de inicio."
    )
    max_booking_days = models.PositiveSmallIntegerField(
        "días de anticipación",
        default=90,
        help_text="Hasta cuántos días después de hoy se puede agendar.",
    )

    class Meta:
        verbose_name = "horario de atención"
        verbose_name_plural = "horario de atención"
        constraints = (
            models.CheckConstraint(condition=Q(id=1), name="business_hours_single_row"),
            models.CheckConstraint(
                condition=Q(closes_at__gt=F("opens_at")), name="business_hours_in_order"
            ),
            models.CheckConstraint(
                condition=Q(slot_minutes__gt=0), name="business_hours_slot_positive"
            ),
        )

    def __str__(self):
        return f"{self.opens_at:%H:%M} a {self.closes_at:%H:%M}"

    def clean(self):
        if self.opens_at and self.closes_at and self.closes_at <= self.opens_at:
            raise ValidationError({"closes_at": "Debe ser después de la hora de apertura."})


class TimeRange(Func):
    """[start, end): touching at one end is not overlapping."""

    function = "TSTZRANGE"
    output_field = DateTimeRangeField()


class Appointment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    client = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="appointments",
        verbose_name="cliente",
        db_index=False,  # Covered by the index with the start.
    )
    service = models.ForeignKey(
        Service, on_delete=models.PROTECT, related_name="appointments", verbose_name="servicio"
    )
    start = models.DateTimeField("inicio")
    # Stored because computing it inside an index is not immutable for PostgreSQL.
    end = models.DateTimeField("fin")
    # Copied from the service when booking: they do not change with it.
    duration = models.PositiveIntegerField("duración (minutos)")
    price = models.PositiveIntegerField("precio (COP)")
    status = models.CharField(
        "estado", max_length=10, choices=Status.choices, default=Status.PENDING
    )
    description = models.TextField("descripción", blank=True)
    cancellation_reason = models.TextField("motivo de cancelación", blank=True)
    created_at = models.DateTimeField("creación", default=timezone.now)
    updated_at = models.DateTimeField("última modificación", default=timezone.now)

    class Meta:
        verbose_name = "cita"
        ordering = ("-start",)
        indexes = (
            models.Index(fields=["start"], name="appointment_start"),
            models.Index(fields=["client", "start"], name="appointment_client_start"),
        )
        constraints = (
            models.CheckConstraint(condition=Q(end__gt=F("start")), name="appointment_in_order"),
            # One agenda for the whole business, whoever the client is.
            ExclusionConstraint(
                name="appointment_no_overlap",
                expressions=[(TimeRange("start", "end", Value("[)")), RangeOperators.OVERLAPS)],
                condition=~Q(status=Status.CANCELED),
            ),
        )

    def __str__(self):
        return f"{timezone.localtime(self.start):%Y-%m-%d %H:%M}"


class AppointmentChange(models.Model):
    """An entry of the history. The author is text: it stays even if the name changes."""

    appointment = models.ForeignKey(Appointment, on_delete=models.CASCADE, related_name="history")
    date = models.DateTimeField("fecha")
    action = models.CharField("acción", max_length=10, choices=Action.choices)
    author = models.CharField("autor", max_length=80)
    detail = models.TextField("detalle", blank=True)

    class Meta:
        verbose_name = "cambio"
        verbose_name_plural = "historial"
        ordering = ("date", "id")

    def __str__(self):
        return f"{self.get_action_display()} por {self.author}"
