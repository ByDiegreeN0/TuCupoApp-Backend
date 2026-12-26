"""
Business dates.

- An INSTANT travels as ISO 8601 in UTC with milliseconds: "2026-12-28T21:00:00.000Z".
- A DAY is a date in Bogota: "2026-12-28".
"""

import re
from datetime import UTC, date, datetime, time
from zoneinfo import ZoneInfo

from django.conf import settings
from django.utils import timezone

BUSINESS_ZONE = ZoneInfo(settings.TIME_ZONE)

# Same abbreviations the app shows.
WEEKDAYS = ("dom", "lun", "mar", "mié", "jue", "vie", "sáb")
MONTHS = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")

DAY_FORMAT = re.compile(r"\d{4}-\d{2}-\d{2}", re.ASCII)
# Far from the limits of datetime, so adding a duration or changing zone never overflows.
FIRST_YEAR, LAST_YEAR = 1900, 2200


def format_instant(instant: datetime) -> str:
    utc = instant.astimezone(UTC)
    return f"{utc:%Y-%m-%dT%H:%M:%S}.{utc.microsecond // 1000:03d}Z"


def parse_instant(text: str) -> datetime:
    """Requires a time zone and drops what is smaller than a millisecond."""
    try:
        instant = datetime.fromisoformat(text)
    except ValueError:
        instant = None
    if instant is None or instant.tzinfo is None or not FIRST_YEAR <= instant.year <= LAST_YEAR:
        raise ValueError("It is not an instant.")
    return instant.astimezone(UTC).replace(microsecond=instant.microsecond // 1000 * 1000)


def parse_day(text: str) -> date:
    try:
        day = date.fromisoformat(text) if DAY_FORMAT.fullmatch(text) else None
    except ValueError:
        day = None
    if day is None or not FIRST_YEAR <= day.year <= LAST_YEAR:
        raise ValueError("It is not a day.")
    return day


def business_day(instant: datetime) -> date:
    return instant.astimezone(BUSINESS_ZONE).date()


def today() -> date:
    return business_day(timezone.now())


def business_instant(day: date, at: time) -> datetime:
    """The instant of a time of the clock in Bogota."""
    return datetime.combine(day, at, tzinfo=BUSINESS_ZONE)


def business_weekday(day: date) -> int:
    """0 = Sunday … 6 = Saturday, like the app. Python starts on Monday."""
    return day.isoweekday() % 7


def format_short_date(instant: datetime) -> str:
    """ "vie 25 dic, 3:30 p. m.", in Bogota."""
    local = instant.astimezone(BUSINESS_ZONE)
    weekday = WEEKDAYS[business_weekday(local.date())]
    period = "a. m." if local.hour < 12 else "p. m."
    hour = local.hour % 12 or 12
    return f"{weekday} {local.day} {MONTHS[local.month - 1]}, {hour}:{local.minute:02d} {period}"
