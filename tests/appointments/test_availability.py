import pytest

from apps.appointments.models import Status
from apps.businesses.models import Business
from tests.helpers import MISSING_ID, assert_error, bogota, iso

MONDAY = "2027-01-04"

pytestmark = pytest.mark.usefixtures("clock")


@pytest.fixture
def free(client_api, service):
    """Free times of a day, as hours of the clock in Bogota."""

    def ask(day=MONDAY, api=client_api, service=service, **params):
        response = api.get("/v1/availability", {"day": day, "serviceId": service.id, **params})
        assert response.status_code == 200, response.content
        times = [f"{hour:02d}:{minute:02d}" for hour in range(24) for minute in (0, 15, 30, 45)]
        by_instant = {iso(bogota(day, time)): time for time in times}
        return [by_instant[instant] for instant in response.json()]

    return ask


def test_business_hours(client_api):
    response = client_api.get("/v1/business-hours")
    assert response.status_code == 200
    assert response.json() == {
        "days": [1, 2, 3, 4, 5, 6],
        "opensAt": "08:00",
        "closesAt": "18:00",
        "slotMinutes": 30,
        "maxBookingDays": 90,
    }


def test_an_empty_day_offers_every_slot_where_the_service_fits(free, make_service):
    times = free()
    assert (times[0], times[1], times[-1], len(times)) == ("08:00", "08:30", "17:00", 19)
    assert free(service=make_service(duration=90))[-1] == "16:30"
    assert free(service=make_service(duration=600)) == ["08:00"]
    assert free(service=make_service(duration=601)) == []


def test_answers_instants(client_api, service):
    response = client_api.get(f"/v1/availability?day={MONDAY}&serviceId={service.id}")
    assert response.json()[0] == "2027-01-04T13:00:00.000Z"


def test_taken_times_are_not_offered(free, make_appointment, make_user):
    make_appointment(bogota(MONDAY, "10:00"), client=make_user("CLIENT"))
    make_appointment(bogota(MONDAY, "14:00"), status=Status.COMPLETED, duration=30)
    make_appointment(bogota(MONDAY, "16:00"), status=Status.CANCELED)
    times = free()
    # 45 minutes: starting at 9:30 would reach the one at 10:00, which ends at 10:45.
    assert {"09:30", "10:00", "10:30", "13:30", "14:00"}.isdisjoint(times)
    assert {"09:00", "11:00", "13:00", "14:30", "16:00"} <= set(times)


def test_today_only_offers_what_is_left(free, clock):
    assert free("2026-12-28")[0] == "09:30"
    clock.set(bogota("2026-12-28", "09:30"))
    assert free("2026-12-28")[0] == "10:00"
    clock.set(bogota("2026-12-28", "17:01"))
    assert free("2026-12-28") == []


def test_today_is_the_day_in_bogota(free, clock):
    # 7:30 p.m. on the 27th in Bogota is already the 28th in UTC.
    clock.set(bogota("2026-12-27", "19:30"))
    assert free("2026-12-28")[0] == "08:00"


@pytest.mark.parametrize("day", ["2026-12-26", "2027-01-03"])
def test_past_and_closed_days_are_empty(free, day):
    assert free(day) == []


def test_days_beyond_the_limit_are_empty(free):
    Business.objects.update(max_booking_days=7)
    assert free("2027-01-04")
    assert free("2027-01-05") == []


def test_a_full_day_is_empty(free, make_appointment):
    make_appointment(bogota(MONDAY, "08:00"), duration=600)
    assert free() == []


def test_uses_the_hours_and_slots_set_by_the_business(free):
    Business.objects.update(days=[0], opens_at="09:00", closes_at="10:00", slot_minutes=15)
    assert free("2027-01-03") == ["09:00", "09:15"]
    assert free(MONDAY) == []


def test_every_time_offered_can_be_booked(free, client_api, service, make_appointment):
    make_appointment(bogota(MONDAY, "10:15"))
    for time in ("09:30", free()[-1]):
        body = {"serviceId": str(service.id), "start": iso(bogota(MONDAY, time)), "description": ""}
        assert client_api.post("/v1/appointments", body).status_code == 201


class TestExclusion:
    def test_an_appointment_does_not_block_its_own_time(self, free, admin_api, make_appointment):
        mine = make_appointment(bogota(MONDAY, "10:00"))
        make_appointment(bogota(MONDAY, "14:00"))
        times = free(api=admin_api, excludeAppointmentId=mine.id)
        assert {"09:30", "10:00", "10:30"} <= set(times)
        assert "14:00" not in times

    def test_it_keeps_its_own_duration_until_it_changes_service(
        self, free, admin_api, service, make_service, make_appointment
    ):
        """It was booked when the service took 30 minutes. Now it takes 45."""
        mine = make_appointment(bogota(MONDAY, "10:00"), duration=30)
        make_appointment(bogota(MONDAY, "14:30"))
        ask = {"api": admin_api, "excludeAppointmentId": mine.id}
        assert {"14:00", "17:30"} <= set(free(**ask))
        other = make_service(duration=45)
        assert {"14:00", "17:30"}.isdisjoint(free(**ask, service=other))
        assert {"14:00", "17:30"}.isdisjoint(free(api=admin_api))

    def test_only_with_an_appointment_that_can_be_seen(
        self, client_api, admin_api, service, make_appointment, make_user
    ):
        foreign = make_appointment(bogota(MONDAY, "10:00"), client=make_user("CLIENT"))
        query = {"day": MONDAY, "serviceId": service.id}
        for api, wrong in (
            (client_api, foreign.id),
            (client_api, "appointment-1"),
            (admin_api, MISSING_ID),
        ):
            response = api.get("/v1/availability", {**query, "excludeAppointmentId": wrong})
            assert_error(response, 404, "NOT_FOUND")


class TestInactiveService:
    @pytest.fixture
    def inactive(self, make_service):
        return make_service(active=False)

    @pytest.mark.parametrize("day", [MONDAY, "2027-01-03", "2028-01-03"])
    def test_has_no_times_whatever_the_day(self, client_api, admin_api, inactive, day):
        """Not even an empty list: that would mean that another day could have some."""
        for api in (client_api, admin_api):
            response = api.get("/v1/availability", {"day": day, "serviceId": inactive.id})
            assert_error(response, 409, "SERVICE_INACTIVE")

    def test_its_appointments_can_still_be_moved(self, free, admin_api, inactive, make_appointment):
        mine = make_appointment(bogota(MONDAY, "10:00"), service=inactive)
        assert "10:30" in free(api=admin_api, service=inactive, excludeAppointmentId=mine.id)

    def test_other_appointments_cannot_change_to_it(self, admin_api, inactive, make_appointment):
        other = make_appointment(bogota(MONDAY, "10:00"))
        query = {"day": MONDAY, "serviceId": inactive.id, "excludeAppointmentId": other.id}
        assert_error(admin_api.get("/v1/availability", query), 409, "SERVICE_INACTIVE")

    def test_an_appointment_that_cannot_be_seen_comes_first(self, client_api, inactive):
        query = {"day": MONDAY, "serviceId": inactive.id, "excludeAppointmentId": MISSING_ID}
        assert_error(client_api.get("/v1/availability", query), 404, "NOT_FOUND")


def test_malformed_queries(client_api, service):
    for query in (
        "",
        f"day={MONDAY}",
        f"serviceId={service.id}",
        f"day=2027-1-4&serviceId={service.id}",
        f"day=tomorrow&serviceId={service.id}",
        f"day=9999-12-31&serviceId={service.id}",
    ):
        assert_error(client_api.get(f"/v1/availability?{query}"), 422, "VALIDATION")
    for wrong in (MISSING_ID, "service-1"):
        response = client_api.get(f"/v1/availability?day={MONDAY}&serviceId={wrong}")
        assert_error(response, 404, "NOT_FOUND")
