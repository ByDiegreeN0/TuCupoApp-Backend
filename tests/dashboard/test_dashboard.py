import pytest

from apps.appointments.models import Status
from tests.helpers import assert_error, bogota, iso


def ask(api, since, until, grouping):
    return api.get("/v1/dashboard", {"from": iso(since), "to": iso(until), "grouping": grouping})


def point(position, completed=0, pending=0, canceled=0) -> dict:
    return {
        "position": position,
        "completed": completed,
        "pending": pending,
        "canceled": canceled,
    }


def test_a_day_by_hour(admin_api, make_appointment):
    for time, status in (
        ("16:00", Status.PENDING),
        ("08:00", Status.COMPLETED),
        ("08:45", Status.COMPLETED),
        ("08:00", Status.CANCELED),
    ):
        make_appointment(bogota("2026-12-28", time), status=status)
    response = ask(admin_api, bogota("2026-12-28", "00:00"), bogota("2026-12-29", "00:00"), "HOUR")
    assert response.status_code == 200
    assert response.json() == {
        "totals": {"booked": 4, "completed": 2, "pending": 1, "canceled": 1},
        "series": [point(8, completed=2, canceled=1), point(16, pending=1)],
    }


def test_counts_in_the_day_of_bogota(admin_api, make_appointment):
    # 8:30 p.m. on the 31st in Bogota is already January 1 in UTC.
    make_appointment(bogota("2026-12-31", "20:30"))
    make_appointment(bogota("2026-12-01", "00:00"))
    since, until = bogota("2026-12-01", "00:00"), bogota("2027-01-01", "00:00")
    assert ask(admin_api, since, until, "DAY").json()["series"] == [
        point(1, pending=1),
        point(31, pending=1),
    ]
    assert ask(admin_api, since, until, "MONTH").json()["series"] == [point(12, pending=2)]
    assert ask(admin_api, since, until, "HOUR").json()["series"] == [
        point(0, pending=1),
        point(20, pending=1),
    ]


def test_from_is_included_and_to_is_not(admin_api, make_appointment):
    make_appointment(bogota("2026-12-28", "10:00"))
    make_appointment(bogota("2026-12-28", "11:00"))
    response = ask(admin_api, bogota("2026-12-28", "10:00"), bogota("2026-12-28", "11:00"), "HOUR")
    assert response.json()["series"] == [point(10, pending=1)]


def test_without_appointments(admin_api):
    at = bogota("2026-12-28", "10:00")
    assert ask(admin_api, at, at, "DAY").json() == {
        "totals": {"booked": 0, "completed": 0, "pending": 0, "canceled": 0},
        "series": [],
    }


@pytest.mark.parametrize(
    "query",
    [
        "",
        "from=2026-12-01T00:00:00Z&to=2027-01-01T00:00:00Z",
        "from=2026-12-01T00:00:00Z&grouping=DAY",
        "to=2026-12-01T00:00:00Z&grouping=DAY",
        "from=2026-12-01&to=2027-01-01T00:00:00Z&grouping=DAY",
        "from=2026-12-01T00:00:00Z&to=2027-01-01T00:00:00Z&grouping=YEAR",
    ],
)
def test_malformed_queries(admin_api, query):
    assert_error(admin_api.get(f"/v1/dashboard?{query}"), 422, "VALIDATION")
