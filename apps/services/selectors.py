from typing import Literal

from django.db.models import QuerySet

from apps.accounts.models import User
from apps.businesses.models import Business
from apps.common.errors import ApiError, ErrorCode
from apps.common.ids import parse_id
from apps.services.models import Service


def list_services(business: Business, *, include_inactive: bool) -> QuerySet[Service]:
    services = Service.objects.filter(business=business)
    return services if include_inactive else services.filter(active=True)


def get_service(
    business: Business, service_id: str, *, lock: Literal["", "use", "change"] = ""
) -> Service:
    """
    One service of the business, or NOT_FOUND. With a lock, until the end of the transaction:

    - "use": it is neither changed nor deleted, but others can read it.
    - "change": nobody else books or changes it.
    """
    services = Service.objects.filter(business=business)
    if lock:
        services = services.select_for_update(no_key=lock == "use")
    service = services.filter(id=parse_id(service_id)).first()
    if service is None:
        raise ApiError(ErrorCode.NOT_FOUND)
    return service


def check_active(service: Service) -> None:
    if not service.active:
        raise ApiError(ErrorCode.SERVICE_INACTIVE)


def get_visible_service(user: User, service_id: str) -> Service:
    """An inactive one exists only for whoever manages services."""
    service = get_service(user.business, service_id)
    if not service.active and not user.can("services.write"):
        raise ApiError(ErrorCode.NOT_FOUND)
    return service
