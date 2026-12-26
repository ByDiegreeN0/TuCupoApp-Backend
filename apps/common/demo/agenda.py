"""A year of appointments and three weeks ahead, always the same for the same day."""

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime, timedelta
from random import Random

from apps.accounts.models import User
from apps.appointments.models import (
    Action,
    Appointment,
    AppointmentChange,
    Status,
)
from apps.appointments.schedule import opening_of, overlaps
from apps.businesses.models import Business
from apps.common.dates import business_day
from apps.common.demo.data import CANCELLATION_REASONS, DESCRIPTIONS
from apps.services.models import Service

DAYS_BACK = 365
DAYS_AHEAD = 21
CANCELED_SHARE = 0.12
# About one visit of the demo client every two weeks.
DEMO_SHARE = 0.012
# Which of the next appointments belong to the demo client: this week and later on.
DEMO_UPCOMING = (3, 18)


@dataclass
class Agenda:
    now: datetime
    business: Business
    services: list[Service]
    admin: User
    demo: User
    others: list[User]
    taken: list[tuple[datetime, datetime]]

    def __post_init__(self):
        self.random = Random(42)  # noqa: S311 - Sample data, not secrets.

    def build(self) -> list[Appointment]:
        appointments = [self._appointment(*time) for time in self._times()]
        ended = [item for item in appointments if item.status == Status.COMPLETED]
        upcoming = [item for item in appointments if item.start > self.now]
        # One that nobody closed: the business must be able to complete or cancel it.
        ended[-1].status = Status.PENDING
        for position in DEMO_UPCOMING:
            upcoming[position].client = self.demo
            upcoming[position].status = Status.PENDING
        return appointments

    def _times(self) -> Iterator[tuple[datetime, Service]]:
        """Free times taken at random, more often as the business grows."""
        today = business_day(self.now)
        slot = timedelta(minutes=self.business.slot_minutes)
        for offset in range(-DAYS_BACK, DAYS_AHEAD + 1):
            opening = opening_of(today + timedelta(days=offset), self.business)
            if opening is None:
                continue
            # Distant days are still filling up.
            growth = 0.35 + 0.3 * (offset + DAYS_BACK) / DAYS_BACK
            occupancy = 0.25 if offset > 7 else growth
            start, closes_at = opening
            while start < closes_at:
                service = self.random.choice(self.services)
                end = start + timedelta(minutes=service.duration)
                fits = end <= closes_at and not overlaps(start, end, self.taken)
                if fits and self.random.random() < occupancy:
                    yield start, service
                    start += slot * -(-service.duration // self.business.slot_minutes)
                else:
                    start += slot

    def _appointment(self, start: datetime, service: Service) -> Appointment:
        end = start + timedelta(minutes=service.duration)
        has_ended = end <= self.now
        client = self.random.choice(self.others)
        if has_ended and self.random.random() < DEMO_SHARE:
            client = self.demo
        if self.random.random() < CANCELED_SHARE:
            status = Status.CANCELED
        else:
            status = Status.COMPLETED if has_ended else Status.PENDING
        booked_before = timedelta(days=self.random.randint(1, 9))
        return Appointment(
            business=self.business,
            client=client,
            service=service,
            start=start,
            end=end,
            duration=service.duration,
            price=service.price,
            status=status,
            description=self.random.choice(DESCRIPTIONS),
            created_at=min(start - booked_before, self.now - timedelta(hours=3)),
        )

    def close(self, appointment: Appointment) -> list[AppointmentChange]:
        """The history that explains the status, and the fields that depend on it."""
        created = AppointmentChange(
            appointment=appointment,
            date=appointment.created_at,
            action=Action.CREATED,
            author=appointment.client.name,
        )
        appointment.updated_at = appointment.created_at
        if appointment.status == Status.PENDING:
            return [created]
        if appointment.status == Status.COMPLETED:
            date, author, reason = appointment.end, self.admin.name, ""
        else:
            before = timedelta(hours=self.random.randint(2, 20))
            date = min(appointment.start - before, self.now - timedelta(hours=1))
            author = appointment.client.name
            reason = self.random.choice(CANCELLATION_REASONS)
        appointment.updated_at = date
        appointment.cancellation_reason = reason
        closed = AppointmentChange(
            appointment=appointment,
            date=date,
            action=Action(appointment.status),
            author=author,
            detail=reason,
        )
        return [created, closed]
