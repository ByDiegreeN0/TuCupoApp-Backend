"""Business hours and times. Pure rules: nothing here touches the database."""

from collections.abc import Iterator
from datetime import date, datetime, timedelta

from apps.appointments.models import BusinessHours
from apps.common.dates import business_day, business_instant, business_weekday


def opening_of(day: date, hours: BusinessHours) -> tuple[datetime, datetime] | None:
    """When it opens and closes that day, or None if it does not open."""
    if business_weekday(day) not in hours.days:
        return None
    return business_instant(day, hours.opens_at), business_instant(day, hours.closes_at)


def is_within_business_hours(start: datetime, end: datetime, hours: BusinessHours) -> bool:
    opening = opening_of(business_day(start), hours)
    return opening is not None and opening[0] <= start and end <= opening[1]


def last_bookable_day(now: datetime, hours: BusinessHours) -> date:
    """Included."""
    return business_day(now) + timedelta(days=hours.max_booking_days)


def is_on_slot(start: datetime, hours: BusinessHours) -> bool:
    """Appointments start only at the times offered: every slot, from opening."""
    opens_at = business_instant(business_day(start), hours.opens_at)
    return (start - opens_at) % timedelta(minutes=hours.slot_minutes) == timedelta(0)


def overlaps(start: datetime, end: datetime, taken: list[tuple[datetime, datetime]]) -> bool:
    """Touching at one end is not overlapping."""
    return any(start < other_end and other_start < end for other_start, other_end in taken)


def slots(
    opening: tuple[datetime, datetime], duration: timedelta, every: timedelta
) -> Iterator[datetime]:
    """Start times where the whole duration fits."""
    start, closes_at = opening
    while start + duration <= closes_at:
        yield start
        start += every
