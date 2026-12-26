from enum import StrEnum

from django.db import transaction

from apps.businesses.models import Business
from apps.services.models import Service
from apps.services.selectors import get_service


class RemovalResult(StrEnum):
    DELETED = "DELETED"
    DEACTIVATED = "DEACTIVATED"


def create_service(business: Business, **data) -> Service:
    return Service.objects.create(business=business, **data)


@transaction.atomic
def replace_service(business: Business, service_id: str, **data) -> Service:
    """Existing appointments keep the price and duration they were booked with."""
    service = get_service(business, service_id, lock="use")
    for field, value in data.items():
        setattr(service, field, value)
    service.save()
    return service


@transaction.atomic
def remove_service(business: Business, service_id: str) -> RemovalResult:
    """One with appointments is only deactivated, to keep the history."""
    service = get_service(business, service_id, lock="change")
    if service.appointments.exists():
        service.active = False
        service.save(update_fields=["active"])
        return RemovalResult.DEACTIVATED
    service.delete()
    return RemovalResult.DELETED
