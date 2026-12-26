from datetime import date, datetime, timedelta

from django.db.models import Q, QuerySet
from django.utils import timezone

from apps.accounts.models import User
from apps.appointments.models import Appointment, BusinessHours, Status
from apps.appointments.schedule import last_bookable_day, opening_of, overlaps, slots
from apps.common.errors import ApiError, ErrorCode
from apps.common.ids import parse_id
from apps.services.selectors import check_active, get_service


def get_business_hours() -> BusinessHours:
    return BusinessHours.objects.get(pk=BusinessHours.ONLY)


def appointments_of(user: User, permission_for_all: str) -> QuerySet[Appointment]:
    """Everyone's with the permission; otherwise, only the user's own."""
    if user.can(permission_for_all):
        return Appointment.objects.all()
    return Appointment.objects.filter(client=user)


def with_details(appointments: QuerySet[Appointment]) -> QuerySet[Appointment]:
    """Brings what every answer needs, without one query per appointment."""
    return appointments.select_related("client", "service").prefetch_related("history")


def find_in(appointments: QuerySet[Appointment], appointment_id: str) -> Appointment:
    """One that exists but is not in the queryset is NOT_FOUND too: it is not revealed."""
    appointment = appointments.filter(id=parse_id(appointment_id)).first()
    if appointment is None:
        raise ApiError(ErrorCode.NOT_FOUND)
    return appointment


def get_appointment(user: User, appointment_id: str) -> Appointment:
    return find_in(with_details(appointments_of(user, "appointments.read")), appointment_id)


def list_appointments(
    user: User,
    *,
    client_id: str = "",
    status: str = "",
    since: datetime | None = None,
    until: datetime | None = None,
    view: str = "",
    order: str = "desc",
) -> QuerySet[Appointment]:
    found = with_details(appointments_of(user, "appointments.read"))
    if client_id and user.can("appointments.read"):
        found = found.filter(client_id=parse_id(client_id))
    if status:
        found = found.filter(status=status)
    if since:
        found = found.filter(start__gte=since)
    if until:
        found = found.filter(start__lt=until)
    if view:
        upcoming = Q(status=Status.PENDING, end__gt=timezone.now())
        found = found.filter(upcoming if view == "UPCOMING" else ~upcoming)
    sign = "" if order == "asc" else "-"
    # The id settles ties, so no appointment repeats or gets lost between pages.
    return found.order_by(f"{sign}start", f"{sign}created_at", "id")


def _occupying(since: datetime, until: datetime, exclude_id=None) -> QuerySet[Appointment]:
    """Appointments that take time between two instants. Canceled ones free theirs."""
    found = Appointment.objects.filter(start__lt=until, end__gt=since)
    return found.exclude(status=Status.CANCELED).exclude(id=exclude_id)


def is_taken(start: datetime, end: datetime, *, exclude_id=None) -> bool:
    return _occupying(start, end, exclude_id).exists()


def free_times(
    user: User, *, day: date, service_id: str, exclude_appointment_id: str = ""
) -> list[datetime]:
    """Start times of a day where the service fits, in order."""
    service = get_service(service_id)
    edited = None
    if exclude_appointment_id:
        edited = find_in(appointments_of(user, "appointments.read"), exclude_appointment_id)
    if edited and edited.service_id == service.id:
        # It keeps its own duration until it changes service, and can be moved even if the
        # service is no longer offered.
        minutes = edited.duration
    else:
        check_active(service)
        minutes = service.duration

    now = timezone.now()
    hours = get_business_hours()
    opening = opening_of(day, hours)
    if opening is None or day > last_bookable_day(now, hours):
        return []
    excluded = edited.id if edited else None
    taken = list(_occupying(*opening, excluded).values_list("start", "end"))
    duration = timedelta(minutes=minutes)
    every = timedelta(minutes=hours.slot_minutes)
    return [
        start
        for start in slots(opening, duration, every)
        if start > now and not overlaps(start, start + duration, taken)
    ]
