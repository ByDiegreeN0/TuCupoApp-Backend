import uuid

from django.db import models

from apps.businesses.models import Business


class FaqItem(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    business = models.ForeignKey(
        Business, on_delete=models.PROTECT, related_name="faq", verbose_name="negocio"
    )
    position = models.PositiveSmallIntegerField("orden", default=0)
    question = models.CharField("pregunta", max_length=200)
    answer = models.TextField("respuesta")

    class Meta:
        verbose_name = "pregunta frecuente"
        verbose_name_plural = "preguntas frecuentes"
        ordering = ("position", "question")

    def __str__(self):
        return self.question
