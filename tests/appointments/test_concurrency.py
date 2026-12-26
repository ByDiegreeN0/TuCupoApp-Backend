"""Real simultaneous requests: each one has its own thread and database connection."""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from django.db import IntegrityError, connection, transaction
from django.utils import timezone
from psycopg.errors import ExclusionViolation

from apps.appointments.models import Appointment, Status
from apps.appointments.services import _check_schedule
from apps.businesses.models import Business
from apps.services.models import Service
from tests.helpers import bogota, iso

MONDAY = "2027-01-04"

pytestmark = [
    pytest.mark.django_db(transaction=True, serialized_rollback=True),
    pytest.mark.usefixtures("clock"),
]


def at_once(*requests) -> list[str]:
    """Sends every request at the same time and returns the code of each answer."""
    barrier = Barrier(len(requests))

    def send(request):
        try:
            barrier.wait(timeout=10)
            response = request()
            body = response.json()
            return body["error"]["code"] if "error" in body else str(response.status_code)
        finally:
            connection.close()

    with ThreadPoolExecutor(len(requests)) as pool:
        return list(pool.map(send, requests))


def booking(api, service, time):
    body = {"serviceId": str(service.id), "start": iso(bogota(MONDAY, time)), "description": ""}
    return lambda: api.post("/v1/appointments", body)


@pytest.mark.parametrize("attempt", range(5))
def test_two_people_confirm_the_same_time(make_user, sign_in, service, attempt):
    phones = [sign_in(make_user("CLIENT")) for _ in range(2)]
    codes = at_once(*(booking(phone, service, "10:00") for phone in phones))
    assert sorted(codes) == ["201", "SCHEDULE_CONFLICT"]
    assert Appointment.objects.count() == 1


@pytest.mark.parametrize("attempt", range(5))
def test_the_same_booking_sent_several_times_is_one(client_api, service, attempt):
    """The app tries again without knowing that the first one is still being saved."""
    codes = at_once(*[booking(client_api, service, "10:00")] * 4)
    assert Counter(codes) == {"201": 1, "200": 3}
    assert Appointment.objects.count() == 1


def test_many_people_want_overlapping_times(make_user, sign_in, service, any_minute):
    times = ["10:00", "10:15", "10:30", "10:44", "10:00", "10:20"]
    requests = [booking(sign_in(make_user("CLIENT")), service, time) for time in times]
    assert Counter(at_once(*requests)) == {"201": 1, "SCHEDULE_CONFLICT": 5}


def test_without_the_previous_check_the_constraint_decides(
    make_user, sign_in, service, monkeypatch
):
    monkeypatch.setattr("apps.appointments.services.is_taken", lambda *args, **kwargs: False)
    phones = [sign_in(make_user("CLIENT")) for _ in range(4)]
    codes = at_once(*(booking(phone, service, "10:00") for phone in phones))
    assert Counter(codes) == {"201": 1, "SCHEDULE_CONFLICT": 3}


@pytest.mark.parametrize("attempt", range(5))
def test_different_services_compete_for_the_same_agenda(
    make_user, sign_in, make_service, monkeypatch, attempt
):
    """There is one agenda, whatever is booked."""
    monkeypatch.setattr("apps.appointments.services.is_taken", lambda *args, **kwargs: False)
    requests = [booking(sign_in(make_user("CLIENT")), make_service(), "10:00") for _ in range(6)]
    assert Counter(at_once(*requests)) == {"201": 1, "SCHEDULE_CONFLICT": 5}


def test_a_booking_waits_for_its_turn_in_the_agenda(client_api, service):
    """
    With the constraint alone, simultaneous inserts wait for each other and
    PostgreSQL cancels some with a deadlock, which would be a 500 for the app.
    """
    with ThreadPoolExecutor(1) as pool:
        with transaction.atomic():
            Business.objects.select_for_update(no_key=True).get()
            waiting = pool.submit(at_once, booking(client_api, service, "10:00"))
            with pytest.raises(TimeoutError):
                waiting.result(timeout=0.5)
        assert waiting.result(timeout=10) == ["201"]


def test_two_businesses_take_the_same_time(make_business, make_user, make_service, sign_in):
    """Each one has its own agenda, and its own turn in it."""
    requests = []
    for business in (make_business(), make_business()):
        phone = sign_in(make_user("CLIENT", business=business))
        requests.append(booking(phone, make_service(business=business), "10:00"))
    assert at_once(*requests) == ["201", "201"]


def test_a_new_account_does_not_wait_for_the_agenda(api, business):
    body = {
        "name": "Laura Gómez",
        "email": "laura@correo.co",
        "phone": "3001234567",
        "password": "Segura123",
        "businessCode": business.code,
    }
    start, end = bogota(MONDAY, "10:00"), bogota(MONDAY, "10:45")
    with ThreadPoolExecutor(1) as pool, transaction.atomic():
        _check_schedule(business, start, end, timezone.now())  # Someone is booking.
        created = pool.submit(at_once, lambda: api.post("/v1/auth/sign-up", body))
        assert created.result(timeout=5) == ["201"]


def test_an_edit_and_a_booking_compete_for_a_time(
    admin_api, make_user, sign_in, service, make_appointment
):
    moved = make_appointment(bogota(MONDAY, "15:00"))
    start = iso(bogota(MONDAY, "10:00"))
    codes = at_once(
        lambda: admin_api.patch(f"/v1/appointments/{moved.id}", {"start": start}),
        booking(sign_in(make_user("CLIENT")), service, "10:00"),
    )
    assert codes in (["200", "SCHEDULE_CONFLICT"], ["SCHEDULE_CONFLICT", "201"])


def test_only_one_closes_an_appointment(admin_api, client_api, make_appointment):
    appointment = make_appointment(bogota(MONDAY, "10:00"))
    path = f"/v1/appointments/{appointment.id}"
    codes = at_once(
        lambda: admin_api.post(f"{path}/complete"),
        lambda: client_api.post(f"{path}/cancel", {"reason": ""}),
        lambda: admin_api.post(f"{path}/cancel", {"reason": ""}),
    )
    assert Counter(codes) == {"200": 1, "APPOINTMENT_NOT_PENDING": 2}
    assert appointment.history.count() == 1


def test_a_service_is_deleted_while_someone_books_it(admin_api, client_api, service):
    codes = at_once(
        lambda: admin_api.delete(f"/v1/services/{service.id}"),
        booking(client_api, service, "10:00"),
    )
    assert codes[0] == "200"
    # Whoever arrives first wins, and nobody is left with a broken appointment.
    if codes[1] == "201":
        assert Service.objects.get().active is False
    else:
        assert codes[1] == "NOT_FOUND"
        assert not Service.objects.exists()


def test_the_database_rejects_overlaps_by_itself(make_appointment):
    first = make_appointment(bogota(MONDAY, "10:00"))
    with pytest.raises(IntegrityError) as failure, transaction.atomic():
        make_appointment(bogota(MONDAY, "10:30"))
    assert isinstance(failure.value.__cause__, ExclusionViolation)
    make_appointment(bogota(MONDAY, "10:45"))
    make_appointment(bogota(MONDAY, "10:30"), status=Status.CANCELED)
    first.status = Status.CANCELED
    first.save()
    make_appointment(bogota(MONDAY, "10:00"))
