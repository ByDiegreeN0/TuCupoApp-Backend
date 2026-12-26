"""Booking: the shape of an appointment and the rules of the agenda."""

import pytest

from apps.appointments.models import Appointment, Status
from apps.businesses.models import Business
from tests.helpers import MISSING_ID, assert_error, bogota, iso

MONDAY = "2027-01-04"
SUNDAY = "2027-01-03"

pytestmark = pytest.mark.usefixtures("clock")


@pytest.fixture
def book(client_api, service):
    def send(at, /, **changes):
        body = {"serviceId": str(service.id), "start": iso(at), "description": "", **changes}
        return client_api.post("/v1/appointments", body)

    return send


def test_answers_the_whole_appointment(book, client_user, service):
    response = book(bogota("2026-12-28", "16:00"), description=" Degradado bajo. ")
    assert response.status_code == 201
    body = response.json()
    assert body == {
        "id": body["id"],
        "clientId": str(client_user.id),
        "serviceId": str(service.id),
        "start": "2026-12-28T21:00:00.000Z",
        "duration": 45,
        "price": 35000,
        "status": "PENDING",
        "description": "Degradado bajo.",
        "cancellationReason": None,
        "createdAt": "2026-12-28T14:10:00.000Z",
        "updatedAt": "2026-12-28T14:10:00.000Z",
        "history": [
            {
                "date": "2026-12-28T14:10:00.000Z",
                "action": "CREATED",
                "author": "Andrés Molina",
                "detail": None,
            }
        ],
        "client": {
            "id": str(client_user.id),
            "name": "Andrés Molina",
            "phone": "3066311418",
            "photo": None,
        },
        "service": {"id": str(service.id), "name": "Corte clásico", "image": None},
    }


def test_client_price_and_duration_are_not_taken_from_the_body(book, client_user, admin):
    body = book(
        bogota(MONDAY, "10:00"),
        clientId=str(admin.id),
        price=1,
        duration=5,
        status="COMPLETED",
    ).json()
    assert body["clientId"] == str(client_user.id)
    assert (body["price"], body["duration"], body["status"]) == (35000, 45, "PENDING")


class TestValidation:
    @pytest.mark.parametrize(
        "change",
        [
            {"serviceId": None},
            {"serviceId": ""},
            {"serviceId": 5},
            {"start": None},
            {"start": "tomorrow"},
            {"start": "2027-01-04T10:00:00"},
            {"start": 1},
            {"description": None},
            {"description": 5},
            {"description": "a" * 301},
        ],
    )
    def test_malformed_data(self, book, change):
        response = book(bogota(MONDAY, "10:00"), **change)
        assert_error(response, 422, "VALIDATION")

    @pytest.mark.parametrize("missing", ["serviceId", "start", "description"])
    def test_every_field_is_required(self, client_api, service, missing):
        body = {"serviceId": str(service.id), "start": "2027-01-04T15:00:00Z", "description": ""}
        del body[missing]
        assert_error(client_api.post("/v1/appointments", body), 422, "VALIDATION")

    def test_reasons_are_checked_in_the_order_of_the_contract(
        self, book, make_service, make_appointment, make_user
    ):
        other = make_user("CLIENT")
        past_sunday = bogota("2026-12-27", "10:00")
        inactive = str(make_service(active=False).id)
        assert_error(book(past_sunday, serviceId=MISSING_ID), 404, "NOT_FOUND")
        assert_error(book(past_sunday, serviceId="service-1"), 404, "NOT_FOUND")
        assert_error(book(past_sunday, serviceId=inactive), 409, "SERVICE_INACTIVE")
        assert_error(book(past_sunday), 422, "PAST_DATE")

        assert_error(book(bogota("2027-04-04", "10:10")), 422, "TOO_FAR_AHEAD")  # Sunday
        make_appointment(bogota(SUNDAY, "10:10"), client=other)
        assert_error(book(bogota(SUNDAY, "10:10")), 422, "OUTSIDE_BUSINESS_HOURS")
        make_appointment(bogota(MONDAY, "10:00"), client=other)
        assert_error(book(bogota(MONDAY, "10:10")), 422, "VALIDATION")
        assert_error(book(bogota(MONDAY, "10:00")), 409, "SCHEDULE_CONFLICT")


class TestPast:
    def test_not_even_the_current_minute(self, book, any_minute):
        assert_error(book(bogota("2026-12-28", "09:09")), 422, "PAST_DATE")
        assert_error(book(bogota("2026-12-28", "09:10")), 422, "PAST_DATE")
        assert book(bogota("2026-12-28", "09:11")).status_code == 201


class TestTooFarAhead:
    """90 days after Monday, December 28 is Sunday, March 28: the limit is set to 91."""

    @pytest.fixture(autouse=True)
    def _limit(self, business):
        Business.objects.update(max_booking_days=91)

    def test_the_last_day_is_included(self, book):
        assert book(bogota("2027-03-29", "17:00")).status_code == 201
        assert_error(book(bogota("2027-03-30", "08:00")), 422, "TOO_FAR_AHEAD")

    def test_the_days_are_those_of_bogota(self, book, clock):
        # 8 p.m. on the 27th in Bogota is already the 28th in UTC.
        clock.set(bogota("2026-12-27", "20:00"))
        assert_error(book(bogota("2027-03-29", "08:00")), 422, "TOO_FAR_AHEAD")

    def test_by_default_it_is_90_days(self):
        assert Business().max_booking_days == 90


class TestSlots:
    @pytest.mark.parametrize("time", ["10:01", "10:15", "10:00:01", "10:00:00.001"])
    def test_only_the_times_offered(self, book, time):
        assert_error(book(bogota(MONDAY, time)), 422, "VALIDATION")

    def test_they_count_from_the_opening(self, book):
        Business.objects.update(opens_at="08:10", slot_minutes=40)
        assert_error(book(bogota(MONDAY, "09:20")), 422, "VALIDATION")
        assert book(bogota(MONDAY, "09:30")).status_code == 201


class TestRepeatedBooking:
    """The answer may get lost on the way: asking again is not a conflict."""

    def test_answers_the_same_appointment(self, book):
        first = book(bogota(MONDAY, "10:00"), description="Primera")
        again = book(bogota(MONDAY, "10:00"), description="Otra")
        assert (first.status_code, again.status_code) == (201, 200)
        assert again.json() == first.json()
        assert Appointment.objects.count() == 1

    def test_is_checked_before_everything_else(self, book, service, clock):
        first = book(bogota(MONDAY, "10:00"))
        service.active = False
        service.save()
        clock.set(bogota(MONDAY, "10:05"))
        assert book(bogota(MONDAY, "10:00")).json()["id"] == first.json()["id"]

    @pytest.mark.parametrize("status", [Status.COMPLETED, Status.CANCELED])
    def test_only_while_it_is_pending(self, book, make_appointment, status):
        make_appointment(bogota(MONDAY, "10:00"), status=status)
        expected = 201 if status == Status.CANCELED else 409
        assert book(bogota(MONDAY, "10:00")).status_code == expected

    def test_only_the_same_person_service_and_time(
        self, book, make_appointment, make_service, make_user
    ):
        make_appointment(bogota(MONDAY, "10:00"), client=make_user("CLIENT"))
        assert_error(book(bogota(MONDAY, "10:00")), 409, "SCHEDULE_CONFLICT")
        assert book(bogota(MONDAY, "11:00")).status_code == 201
        other = str(make_service().id)
        assert_error(book(bogota(MONDAY, "11:00"), serviceId=other), 409, "SCHEDULE_CONFLICT")
        assert_error(book(bogota(MONDAY, "11:30")), 409, "SCHEDULE_CONFLICT")


class TestBusinessHours:
    @pytest.fixture(autouse=True)
    def _any_minute(self, any_minute):
        pass

    @pytest.mark.parametrize("time", ["08:00", "17:15"])
    def test_fits_exactly_at_both_ends(self, book, time):
        assert book(bogota(MONDAY, time)).status_code == 201

    @pytest.mark.parametrize("time", ["07:59", "17:15:00.001", "17:16", "17:59", "18:00", "23:30"])
    def test_the_whole_appointment_must_fit(self, book, time):
        assert_error(book(bogota(MONDAY, time)), 422, "OUTSIDE_BUSINESS_HOURS")

    def test_closed_days(self, book):
        assert_error(book(bogota(SUNDAY, "10:00")), 422, "OUTSIDE_BUSINESS_HOURS")
        assert book(bogota("2027-01-02", "10:00")).status_code == 201  # Saturday

    def test_uses_the_hours_set_by_the_business(self, book):
        Business.objects.update(days=[0], opens_at="20:00", closes_at="23:00")
        # 8 p.m. on Sunday in Bogota is already Monday in UTC.
        assert book(bogota(SUNDAY, "20:00")).status_code == 201
        assert_error(book(bogota(MONDAY, "20:00")), 422, "OUTSIDE_BUSINESS_HOURS")


class TestOverlaps:
    """There is one agenda. The existing appointment goes from 10:00 to 10:45."""

    @pytest.fixture(autouse=True)
    def _any_minute(self, any_minute):
        pass

    @pytest.mark.parametrize("time", ["09:16", "09:30", "10:00", "10:15", "10:44"])
    def test_does_not_overlap_another_even_from_another_client(
        self, book, make_appointment, make_user, time
    ):
        make_appointment(bogota(MONDAY, "10:00"), client=make_user("CLIENT"))
        assert_error(book(bogota(MONDAY, time)), 409, "SCHEDULE_CONFLICT")

    @pytest.mark.parametrize("time", ["09:15", "10:45"])
    def test_touching_is_not_overlapping(self, book, make_appointment, time):
        make_appointment(bogota(MONDAY, "10:00"))
        assert book(bogota(MONDAY, time)).status_code == 201

    def test_does_not_contain_a_shorter_one(self, book, make_appointment, make_service):
        make_appointment(bogota(MONDAY, "10:15"), duration=15)
        assert_error(book(bogota(MONDAY, "10:00")), 409, "SCHEDULE_CONFLICT")
        long = make_service(duration=120)
        response = book(bogota(MONDAY, "09:00"), serviceId=str(long.id))
        assert_error(response, 409, "SCHEDULE_CONFLICT")

    def test_a_completed_one_keeps_its_time_and_a_canceled_one_frees_it(
        self, book, make_appointment
    ):
        make_appointment(bogota(MONDAY, "10:00"), status=Status.COMPLETED)
        make_appointment(bogota(MONDAY, "12:00"), status=Status.CANCELED)
        assert_error(book(bogota(MONDAY, "10:00")), 409, "SCHEDULE_CONFLICT")
        assert book(bogota(MONDAY, "12:00")).status_code == 201

    def test_the_database_has_the_last_word(self, book, make_appointment, monkeypatch):
        """If the check failed to see the other one, the constraint does."""
        make_appointment(bogota(MONDAY, "10:00"))
        monkeypatch.setattr("apps.appointments.services.is_taken", lambda *args, **kwargs: False)
        assert_error(book(bogota(MONDAY, "10:30")), 409, "SCHEDULE_CONFLICT")
        assert Appointment.objects.count() == 1
