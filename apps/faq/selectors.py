from django.db.models import QuerySet

from apps.businesses.models import Business
from apps.faq.models import FaqItem


def list_faq(business: Business) -> QuerySet[FaqItem]:
    return FaqItem.objects.filter(business=business)
