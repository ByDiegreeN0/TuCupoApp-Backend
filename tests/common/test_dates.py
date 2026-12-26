from datetime import UTC, date, datetime

import pytest

from apps.common.dates import (
    business_day,
    business_weekday,
    format_instant,
    format_short_date,
    parse_day,
    parse_instant,
)


def test_instants_are_utc_with_milliseconds_and_z():
    assert format_instant(datetime(2026, 12, 28, 21, tzinfo=UTC)) == "2026-12-28T21:00:00.000Z"
    precise = datetime(2026, 12, 28, 21, 0, 5, 123999, tzinfo=UTC)
    assert format_instant(precise) == "2026-12-28T21:00:05.123Z"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("2026-12-28T21:00:00.000Z", datetime(2026, 12, 28, 21, tzinfo=UTC)),
        ("2026-12-28T16:00:00-05:00", datetime(2026, 12, 28, 21, tzinfo=UTC)),
        ("2026-12-28T21:00:00.123456Z", datetime(2026, 12, 28, 21, 0, 0, 123000, tzinfo=UTC)),
    ],
)
def test_reads_instants(text, expected):
    assert parse_instant(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "",
        "tomorrow",
        "2026-12-28",
        "2026-12-28T21:00:00",  # Without a zone it could be any hour.
        "2026-13-28T21:00:00Z",
        "0001-01-01T00:00:00Z",
        "9999-12-31T23:59:59Z",
    ],
)
def test_rejects_what_is_not_an_instant(text):
    with pytest.raises(ValueError, match="instant"):
        parse_instant(text)


def test_reads_days():
    assert parse_day("2026-12-28") == date(2026, 12, 28)


@pytest.mark.parametrize(
    "text", ["", "2026-2-3", "20261228", "2026-W53-1", "2026-02-30", "9999-12-31"]
)
def test_rejects_what_is_not_a_day(text):
    with pytest.raises(ValueError, match="day"):
        parse_day(text)


def test_an_instant_near_midnight_utc_belongs_to_the_day_in_bogota():
    # 03:00 UTC on the 29th is still 10:00 p.m. on the 28th in Bogota.
    assert business_day(datetime(2026, 12, 29, 3, tzinfo=UTC)) == date(2026, 12, 28)
    assert business_day(datetime(2026, 12, 29, 5, tzinfo=UTC)) == date(2026, 12, 29)


def test_weekdays_count_from_sunday():
    assert business_weekday(date(2026, 12, 27)) == 0  # Sunday
    assert business_weekday(date(2026, 12, 28)) == 1  # Monday
    assert business_weekday(date(2027, 1, 2)) == 6  # Saturday


@pytest.mark.parametrize(
    ("instant", "expected"),
    [
        (datetime(2026, 12, 25, 20, 30, tzinfo=UTC), "vie 25 dic, 3:30 p. m."),
        (datetime(2026, 12, 26, 13, 5, tzinfo=UTC), "sáb 26 dic, 8:05 a. m."),
        (datetime(2027, 1, 6, 17, 0, tzinfo=UTC), "mié 6 ene, 12:00 p. m."),
        (datetime(2027, 1, 6, 5, 0, tzinfo=UTC), "mié 6 ene, 12:00 a. m."),
    ],
)
def test_short_dates_read_like_the_app(instant, expected):
    assert format_short_date(instant) == expected
