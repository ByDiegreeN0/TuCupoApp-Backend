from django.db.models import QuerySet

from apps.faq.models import FaqItem


def list_faq() -> QuerySet[FaqItem]:
    return FaqItem.objects.all()
