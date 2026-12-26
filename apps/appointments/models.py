"""The agenda: appointments and their history. The hours are in the business."""

import uuid

from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateTimeRangeField, RangeOperators
from django.db import models
from django.db.models import F, Func, Q, Value
from django.utils import timezone

from apps.accounts.models import User
from apps.businesses.models import Business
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


class TimeRange(Func):
    """[start, end): touching at one end is not overlapping."""

    function = "TSTZRANGE"
    output_field = DateTimeRangeField()


class Appointment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    # The one of the client and of the service. Repeated here for the constraint.
    business = models.ForeignKey(
        Business,
        on_delete=models.PROTECT,
        related_name="appointments",
        verbose_name="negocio",
        db_index=False,  # Covered by the index with the start.
    )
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
            models.Index(fields=["business", "start"], name="appointment_business_start"),
            models.Index(fields=["client", "start"], name="appointment_client_start"),
        )
        constraints = (
            models.CheckConstraint(condition=Q(end__gt=F("start")), name="appointment_in_order"),
            # One agenda for each business, whoever the client is.
            ExclusionConstraint(
                name="appointment_no_overlap",
                expressions=[
                    ("business", RangeOperators.EQUAL),
                    (TimeRange("start", "end", Value("[)")), RangeOperators.OVERLAPS),
                ],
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
