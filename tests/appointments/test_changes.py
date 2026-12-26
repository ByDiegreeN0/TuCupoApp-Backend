"""Editing, completing and canceling."""

from datetime import timedelta

import pytest

from apps.appointments.models import Appointment, Status
from tests.conftest import NOW
from tests.helpers import MISSING_ID, assert_error, bogota, iso

MONDAY = "2027-01-04"
CLOSED = [Status.COMPLETED, Status.CANCELED]

pytestmark = pytest.mark.usefixtures("clock")


@pytest.fixture
def appointment(make_appointment):
    return make_appointment(bogota(MONDAY, "10:00"))


@pytest.fixture
def edit(admin_api, appointment):
    def send(target=appointment, **changes):
        return admin_api.patch(f"/v1/appointments/{target.id}", changes)

    return send


class TestEdit:
    def test_moves_it(self, edit, clock):
        clock.set(NOW + timedelta(hours=1))
        response = edit(start=iso(bogota("2027-01-08", "15:30")))
        assert response.status_code == 200
        body = response.json()
        assert body["start"] == "2027-01-08T20:30:00.000Z"
        assert body["updatedAt"] == "2026-12-28T15:10:00.000Z"
        assert body["history"][-1] == {
            "date": "2026-12-28T15:10:00.000Z",
            "action": "EDITED",
            "author": "Carolina Duarte",
            "detail": "Nueva fecha: vie 8 ene, 3:30 p. m.",
        }

    def test_a_new_service_brings_its_current_price_and_duration(self, edit, make_service):
        color = make_service(name="Color", duration=90, price=95000)
        body = edit(serviceId=str(color.id)).json()
        assert (body["serviceId"], body["duration"], body["price"]) == (str(color.id), 90, 95000)
        assert body["service"] == {"id": str(color.id), "name": "Color", "image": None}
        assert body["history"][-1]["detail"] == "Nuevo servicio"

    def test_describes_every_change(self, edit, make_service):
        other = make_service(duration=30)
        body = edit(
            description="Es para un evento.",
            start=iso(bogota("2027-01-08", "08:00")),
            serviceId=str(other.id),
        ).json()
        assert body["description"] == "Es para un evento."
        assert body["history"][-1]["detail"] == (
            "Nuevo servicio. Nueva fecha: vie 8 ene, 8:00 a. m.. Nueva descripción"
        )

    def test_without_changes_nothing_is_recorded(self, edit, appointment, service, clock):
        before = Appointment.objects.get().updated_at
        clock.set(NOW + timedelta(hours=1))
        for changes in (
            {},
            {"description": ""},
            {
                "serviceId": str(service.id),
                "start": iso(appointment.start),
                "description": "  ",
            },
            {"price": 1, "duration": 5, "status": "CANCELED", "clientId": MISSING_ID},
        ):
            response = edit(**changes)
            assert response.status_code == 200
            assert response.json()["history"] == []
        saved = Appointment.objects.get()
        assert (saved.updated_at, saved.price, saved.status) == (before, 35000, "PENDING")

    def test_keeping_its_service_is_allowed_even_if_inactive(self, edit, service):
        service.active = False
        service.save()
        assert edit(serviceId=str(service.id), description="Hola").status_code == 200

    def test_the_new_service_must_be_bookable(self, edit, make_service):
        inactive = make_service(active=False)
        assert_error(edit(serviceId=str(inactive.id)), 409, "SERVICE_INACTIVE")
        assert_error(edit(serviceId=MISSING_ID), 404, "NOT_FOUND")
        assert_error(edit(serviceId="service-1"), 404, "NOT_FOUND")

    def test_the_schedule_is_checked_when_the_time_changes(self, edit, make_appointment):
        make_appointment(bogota(MONDAY, "14:00"))
        assert_error(edit(start=iso(bogota("2026-12-28", "08:00"))), 422, "PAST_DATE")
        assert_error(edit(start=iso(bogota("2027-04-05", "10:00"))), 422, "TOO_FAR_AHEAD")
        assert_error(edit(start=iso(bogota(MONDAY, "17:30"))), 422, "OUTSIDE_BUSINESS_HOURS")
        assert_error(edit(start=iso(bogota(MONDAY, "13:15"))), 422, "VALIDATION")
        assert_error(edit(start=iso(bogota(MONDAY, "14:30"))), 409, "SCHEDULE_CONFLICT")
        assert edit(start=iso(bogota(MONDAY, "13:00"))).status_code == 200

    def test_it_does_not_overlap_itself(self, edit):
        assert edit(start=iso(bogota(MONDAY, "10:30"))).status_code == 200

    def test_the_schedule_is_checked_when_the_duration_changes(
        self, edit, make_appointment, make_service
    ):
        make_appointment(bogota(MONDAY, "10:45"))
        longer, same = make_service(duration=60), make_service(duration=45, price=1000)
        assert_error(edit(serviceId=str(longer.id)), 409, "SCHEDULE_CONFLICT")
        assert edit(serviceId=str(same.id)).json()["price"] == 1000

    def test_one_that_already_started_can_be_corrected(self, edit, make_appointment, make_service):
        started = make_appointment(bogota("2026-12-28", "09:00"))
        same_duration = make_service(duration=45)
        assert edit(started, description="Llegó tarde").status_code == 200
        assert edit(started, serviceId=str(same_duration.id)).status_code == 200
        longer = make_service(duration=60)
        assert_error(edit(started, serviceId=str(longer.id)), 422, "PAST_DATE")

    @pytest.mark.parametrize(
        "changes",
        [
            {"start": None},
            {"start": "tomorrow"},
            {"serviceId": None},
            {"description": None},
            {"description": "a" * 301},
        ],
    )
    def test_malformed_data(self, edit, changes):
        assert_error(edit(**changes), 422, "VALIDATION")

    def test_the_database_has_the_last_word(self, edit, make_appointment, monkeypatch):
        make_appointment(bogota(MONDAY, "14:00"))
        monkeypatch.setattr("apps.appointments.services.is_taken", lambda *args, **kwargs: False)
        assert_error(edit(start=iso(bogota(MONDAY, "14:00"))), 409, "SCHEDULE_CONFLICT")


class TestComplete:
    def test_completes_it(self, admin_api, appointment):
        response = admin_api.post(f"/v1/appointments/{appointment.id}/complete")
        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "COMPLETED"
        assert body["updatedAt"] == "2026-12-28T14:10:00.000Z"
        assert body["history"][-1] == {
            "date": "2026-12-28T14:10:00.000Z",
            "action": "COMPLETED",
            "author": "Carolina Duarte",
            "detail": None,
        }


class TestCancel:
    def cancel(self, api, appointment, body=None):
        return api.post(f"/v1/appointments/{appointment.id}/cancel", body)

    def test_a_client_cancels_its_own_with_a_reason(self, client_api, appointment):
        response = self.cancel(client_api, appointment, {"reason": " Me surgió un viaje "})
        assert response.status_code == 200
        body = response.json()
        assert (body["status"], body["cancellationReason"]) == ("CANCELED", "Me surgió un viaje")
        assert body["history"][-1] == {
            "date": "2026-12-28T14:10:00.000Z",
            "action": "CANCELED",
            "author": "Andrés Molina",
            "detail": "Me surgió un viaje",
        }

    @pytest.mark.parametrize("body", [{"reason": ""}, {"reason": "  "}, {"reason": None}, {}, None])
    def test_the_reason_is_optional(self, admin_api, appointment, body):
        answer = self.cancel(admin_api, appointment, body).json()
        assert answer["cancellationReason"] is None
        assert answer["history"][-1]["detail"] is None

    @pytest.mark.parametrize("reason", [5, ["a"], "a" * 201])
    def test_a_malformed_reason(self, admin_api, appointment, reason):
        response = self.cancel(admin_api, appointment, {"reason": reason})
        assert_error(response, 422, "VALIDATION")

    def test_frees_the_time(self, client_api, appointment, service):
        self.cancel(client_api, appointment, {"reason": ""})
        body = {"serviceId": str(service.id), "start": iso(appointment.start), "description": ""}
        assert client_api.post("/v1/appointments", body).status_code == 201


class TestStatus:
    @pytest.mark.parametrize("status", CLOSED)
    def test_only_a_pending_one_changes(self, admin_api, client_api, make_appointment, status):
        path = f"/v1/appointments/{make_appointment(bogota(MONDAY, '12:00'), status=status).id}"
        for response in (
            admin_api.patch(path, {"description": "Hola"}),
            admin_api.patch(path, {}),
            admin_api.post(f"{path}/complete"),
            admin_api.post(f"{path}/cancel", {"reason": ""}),
            client_api.post(f"{path}/cancel", {"reason": ""}),
        ):
            assert_error(response, 409, "APPOINTMENT_NOT_PENDING")

    @pytest.mark.parametrize("wrong", [MISSING_ID, "appointment-1"])
    def test_missing_ones(self, admin_api, wrong):
        path = f"/v1/appointments/{wrong}"
        for response in (
            admin_api.get(path),
            admin_api.patch(path, {}),
            admin_api.post(f"{path}/complete"),
            admin_api.post(f"{path}/cancel", {"reason": ""}),
        ):
            assert_error(response, 404, "NOT_FOUND")


class TestOwnership:
    def test_a_client_cannot_see_or_cancel_the_ones_of_others(
        self, appointment, make_user, sign_in
    ):
        other = sign_in(make_user("CLIENT"))
        assert_error(other.get(f"/v1/appointments/{appointment.id}"), 404, "NOT_FOUND")
        response = other.post(f"/v1/appointments/{appointment.id}/cancel", {"reason": ""})
        assert_error(response, 404, "NOT_FOUND")
        appointment.refresh_from_db()
        assert appointment.status == Status.PENDING

    def test_a_client_cannot_edit_or_complete_not_even_its_own(self, client_api, appointment):
        path = f"/v1/appointments/{appointment.id}"
        assert_error(client_api.patch(path, {"description": "Hola"}), 403, "FORBIDDEN")
        assert_error(client_api.post(f"{path}/complete"), 403, "FORBIDDEN")
