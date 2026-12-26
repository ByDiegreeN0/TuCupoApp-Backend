import uuid

from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.businesses.models import Business
from apps.images.validators import validate_reference


class Service(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    business = models.ForeignKey(
        Business, on_delete=models.PROTECT, related_name="services", verbose_name="negocio"
    )
    name = models.CharField("nombre", max_length=60)
    description = models.CharField("descripción", max_length=200, blank=True)
    image = models.CharField(
        "imagen",
        max_length=500,
        blank=True,
        validators=[validate_reference],
        help_text="Imagen guardada o dirección web.",
    )
    duration = models.PositiveIntegerField("duración (minutos)")
    price = models.PositiveIntegerField("precio (COP)")
    active = models.BooleanField(
        "activo", default=True, help_text="Los clientes solo ven y reservan los activos."
    )
    created_at = models.DateTimeField("creación", default=timezone.now, editable=False)

    class Meta:
        verbose_name = "servicio"
        # The newest first, so whoever creates one sees it at the top.
        ordering = ("-created_at", "name")
        constraints = (
            models.CheckConstraint(
                condition=Q(duration__gt=0, duration__lte=24 * 60), name="service_duration_valid"
            ),
            models.CheckConstraint(condition=Q(price__gt=0), name="service_price_positive"),
        )

    def __str__(self):
        return self.name
