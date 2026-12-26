import pytest

from apps.appointments.models import Status
from apps.services.models import Service
from tests.helpers import MISSING_ID, assert_error, bogota

DATA = {
    "name": "Mascarilla negra",
    "description": "",
    "image": None,
    "duration": 30,
    "price": 20000,
    "active": True,
}


@pytest.fixture
def inactive(make_service):
    return make_service(name="Retirado", active=False)


class TestList:
    def test_answers_a_plain_list_with_every_field(self, client_api, service):
        response = client_api.get("/v1/services")
        assert response.status_code == 200
        assert response.json() == [
            {
                "id": str(service.id),
                "name": "Corte clásico",
                "description": "Corte a tijera o máquina.",
                "image": None,
                "duration": 45,
                "price": 35000,
                "active": True,
            }
        ]

    @pytest.mark.parametrize(
        ("query", "names"),
        [
            ("", ["Corte clásico"]),
            ("?includeInactive=false", ["Corte clásico"]),
            ("?includeInactive=true", ["Retirado", "Corte clásico"]),
        ],
    )
    def test_an_admin_can_include_the_inactive_ones(
        self, admin_api, service, inactive, query, names
    ):
        found = admin_api.get(f"/v1/services{query}").json()
        assert [item["name"] for item in found] == names

    def test_a_client_never_sees_the_inactive_ones(self, client_api, service, inactive):
        found = client_api.get("/v1/services?includeInactive=true").json()
        assert [item["name"] for item in found] == ["Corte clásico"]


class TestDetail:
    def test_answers_one(self, client_api, service):
        response = client_api.get(f"/v1/services/{service.id}")
        assert response.status_code == 200
        assert response.json()["id"] == str(service.id)

    def test_an_inactive_one_exists_only_for_whoever_manages_them(
        self, client_api, admin_api, inactive
    ):
        assert_error(client_api.get(f"/v1/services/{inactive.id}"), 404, "NOT_FOUND")
        assert admin_api.get(f"/v1/services/{inactive.id}").json()["active"] is False

    @pytest.mark.parametrize("wrong", [MISSING_ID, "service-1", "1", "%00", "ñ"])
    def test_unknown_or_malformed_ids(self, client_api, wrong):
        assert_error(client_api.get(f"/v1/services/{wrong}"), 404, "NOT_FOUND")


class TestWrite:
    def test_creates(self, admin_api):
        response = admin_api.post("/v1/services", DATA)
        assert response.status_code == 201
        body = response.json()
        assert body == {"id": body["id"], **DATA}
        assert admin_api.get(f"/v1/services/{body['id']}").json() == body

    def test_replaces(self, admin_api, service):
        response = admin_api.put(f"/v1/services/{service.id}", {**DATA, "active": False})
        assert response.status_code == 200
        assert response.json() == {"id": str(service.id), **DATA, "active": False}

    def test_replacing_a_missing_one(self, admin_api):
        assert_error(admin_api.put(f"/v1/services/{MISSING_ID}", DATA), 404, "NOT_FOUND")

    @pytest.mark.parametrize(
        "change",
        [
            {"name": " a "},
            {"name": "a" * 61},
            {"name": None},
            {"description": "a" * 201},
            {"description": None},
            {"duration": 0},
            {"duration": -30},
            {"duration": 45.5},
            {"duration": "45"},
            {"duration": True},
            {"duration": 10**12},
            {"price": 0},
            {"price": 10**12},
            {"price": None},
            {"image": "photo.jpg"},
            {"image": "ftp://correo.co/a.jpg"},
            {"image": "javascript:alert(1)"},
            {"image": 5},
            {"active": "yes"},
            {"active": None},
        ],
    )
    def test_rejects_malformed_data(self, admin_api, service, change):
        body = {**DATA, **change}
        assert_error(admin_api.post("/v1/services", body), 422, "VALIDATION")
        assert_error(admin_api.put(f"/v1/services/{service.id}", body), 422, "VALIDATION")

    @pytest.mark.parametrize("missing", list(DATA))
    def test_every_field_is_required(self, admin_api, service, missing):
        body = {key: value for key, value in DATA.items() if key != missing}
        assert_error(admin_api.post("/v1/services", body), 422, "VALIDATION")
        assert_error(admin_api.put(f"/v1/services/{service.id}", body), 422, "VALIDATION")

    def test_accepts_an_address_from_another_server(self, admin_api):
        image = "https://cdn.ejemplo.com/corte.jpg"
        response = admin_api.post("/v1/services", {**DATA, "image": image})
        assert response.json()["image"] == image

    def test_does_not_change_existing_appointments(self, admin_api, service, make_appointment):
        appointment = make_appointment(bogota("2027-01-04", "10:00"))
        admin_api.put(f"/v1/services/{service.id}", {**DATA, "price": 99000, "duration": 90})
        found = admin_api.get(f"/v1/appointments/{appointment.id}").json()
        assert (found["price"], found["duration"]) == (35000, 45)


class TestDelete:
    def test_deletes_one_without_appointments(self, admin_api, service):
        response = admin_api.delete(f"/v1/services/{service.id}")
        assert (response.status_code, response.json()) == (200, {"result": "DELETED"})
        assert not Service.objects.exists()

    @pytest.mark.parametrize("status", list(Status))
    def test_deactivates_one_with_appointments_in_any_status(
        self, admin_api, service, make_appointment, status
    ):
        make_appointment(bogota("2027-01-04", "10:00"), status=status)
        response = admin_api.delete(f"/v1/services/{service.id}")
        assert (response.status_code, response.json()) == (200, {"result": "DEACTIVATED"})
        service.refresh_from_db()
        assert service.active is False

    def test_a_missing_one(self, admin_api):
        assert_error(admin_api.delete(f"/v1/services/{MISSING_ID}"), 404, "NOT_FOUND")
