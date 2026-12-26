"""Booking and changing appointments. Every rule of the agenda is applied here."""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone
from psycopg.errors import ExclusionViolation

from apps.accounts.models import User
from apps.appointments.models import (
    Action,
    Appointment,
    AppointmentChange,
    Status,
)
from apps.appointments.schedule import (
    is_on_slot,
    is_within_business_hours,
    last_bookable_day,
)
from apps.appointments.selectors import appointments_of, find_in, is_taken, with_details
from apps.businesses.models import Business
from apps.common.dates import business_day, format_short_date
from apps.common.errors import ApiError, ErrorCode
from apps.services.selectors import check_active, get_service


@contextmanager
def _agenda_transaction() -> Iterator[None]:
    """All or nothing. If two changes reach the same time, the database accepts one."""
    try:
        with transaction.atomic():
            yield
    except IntegrityError as error:
        if isinstance(error.__cause__, ExclusionViolation):
            raise ApiError(ErrorCode.SCHEDULE_CONFLICT) from error
        raise


def _check_schedule(
    business: Business, start: datetime, end: datetime, now: datetime, *, exclude_id=None
) -> None:
    """Raises the first reason why it does not fit, in the order of the contract."""
    if start <= now:
        raise ApiError(ErrorCode.PAST_DATE)
    # Locking the business makes the changes to its agenda wait for each other: the
    # second one already sees the appointment of the first. The constraint alone is not
    # enough: simultaneous inserts can end in a deadlock. With "no_key", whoever only
    # refers to the business, like a new account, does not wait.
    business = Business.objects.select_for_update(no_key=True).get(pk=business.pk)
    if business_day(start) > last_bookable_day(now, business):
        raise ApiError(ErrorCode.TOO_FAR_AHEAD)
    if not is_within_business_hours(start, end, business):
        raise ApiError(ErrorCode.OUTSIDE_BUSINESS_HOURS)
    if not is_on_slot(start, business):
        raise ApiError(ErrorCode.VALIDATION, "La hora no cae en un turno.")
    if is_taken(business, start, end, exclude_id=exclude_id):
        raise ApiError(ErrorCode.SCHEDULE_CONFLICT)


def _lock_pending(appointments, appointment_id: str) -> Appointment:
    """Nobody else changes it until the end of the transaction."""
    appointment = find_in(appointments.select_for_update(), appointment_id)
    if appointment.status != Status.PENDING:
        raise ApiError(ErrorCode.APPOINTMENT_NOT_PENDING)
    return appointment


def _record(
    appointment: Appointment, action: Action, author: User, now: datetime, detail: str = ""
) -> None:
    AppointmentChange.objects.create(
        appointment=appointment, date=now, action=action, author=author.name, detail=detail
    )


def _answer(appointment: Appointment) -> Appointment:
    return with_details(Appointment.objects.all()).get(id=appointment.id)


def book_appointment(
    *, client: User, service_id: str, start: datetime, description: str
) -> tuple[Appointment, bool]:
    """
    The appointment and whether it is new. Asking again for the same one answers
    the existing one: the first answer may have been lost on the way.
    """
    now = timezone.now()
    with _agenda_transaction():
        # The lock also makes the same booking, sent twice at once, wait for the first.
        service = get_service(client.business, service_id, lock="use")
        repeated = Appointment.objects.filter(
            client=client, service=service, start=start, status=Status.PENDING
        ).first()
        if repeated:
            return _answer(repeated), False
        check_active(service)
        end = start + timedelta(minutes=service.duration)
        _check_schedule(client.business, start, end, now)
        appointment = Appointment.objects.create(
            business=client.business,
            client=client,
            service=service,
            start=start,
            end=end,
            duration=service.duration,
            price=service.price,
            description=description,
            created_at=now,
            updated_at=now,
        )
        _record(appointment, Action.CREATED, client, now)
    return _answer(appointment), True


def edit_appointment(
    appointment_id: str,
    *,
    author: User,
    service_id: str | None = None,
    start: datetime | None = None,
    description: str | None = None,
) -> Appointment:
    """Changes only what is given and is different. Without changes, nothing is recorded."""
    now = timezone.now()
    details = []
    with _agenda_transaction():
        appointment = _lock_pending(appointments_of(author, "appointments.write"), appointment_id)
        previous_start, previous_duration = appointment.start, appointment.duration

        if service_id is not None and service_id.lower() != str(appointment.service_id):
            appointment.service = get_service(author.business, service_id, lock="use")
            check_active(appointment.service)
            appointment.duration = appointment.service.duration
            appointment.price = appointment.service.price
            details.append("Nuevo servicio")
        if start is not None and start != previous_start:
            appointment.start = start
            details.append(f"Nueva fecha: {format_short_date(start)}")
        if description is not None and description != appointment.description:
            appointment.description = description
            details.append("Nuevo comentario")

        if details:
            appointment.end = appointment.start + timedelta(minutes=appointment.duration)
            schedule = (appointment.start, appointment.duration)
            if schedule != (previous_start, previous_duration):
                _check_schedule(
                    author.business,
                    appointment.start,
                    appointment.end,
                    now,
                    exclude_id=appointment.id,
                )
            appointment.updated_at = now
            appointment.save()
            # The hour already ends in a period: "4:00 p. m.".
            detail = ". ".join(details).replace("..", ".")
            _record(appointment, Action.EDITED, author, now, detail)
    return _answer(appointment)


@transaction.atomic
def complete_appointment(appointment_id: str, *, author: User) -> Appointment:
    now = timezone.now()
    appointment = _lock_pending(appointments_of(author, "appointments.write"), appointment_id)
    appointment.status = Status.COMPLETED
    appointment.updated_at = now
    appointment.save(update_fields=["status", "updated_at"])
    _record(appointment, Action.COMPLETED, author, now)
    return _answer(appointment)


@transaction.atomic
def cancel_appointment(appointment_id: str, *, author: User, reason: str) -> Appointment:
    """Frees its time. Without "appointments.write", only one's own."""
    now = timezone.now()
    appointment = _lock_pending(appointments_of(author, "appointments.write"), appointment_id)
    appointment.status = Status.CANCELED
    appointment.cancellation_reason = reason
    appointment.updated_at = now
    appointment.save(update_fields=["status", "cancellation_reason", "updated_at"])
    _record(appointment, Action.CANCELED, author, now, reason)
    return _answer(appointment)
