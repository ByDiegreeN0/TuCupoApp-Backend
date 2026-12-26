import pytest

from apps.appointments.models import Status
from tests.helpers import MISSING_ID, assert_error, bogota


@pytest.fixture
def laura(make_user):
    return make_user(
        "CLIENT",
        name="Laura Gómez",
        email="laura@correo.co",
        phone="3009876543",
        birth_date="2001-07-15",
        notes="Alergia a productos con fragancia.",
        registered_at=bogota("2025-11-24", "10:00"),
    )


def names(response) -> list[str]:
    assert response.status_code == 200, response.content
    return [item["name"] for item in response.json()["items"]]


class TestList:
    def test_answers_a_page_with_every_field(self, admin_api, laura):
        response = admin_api.get("/v1/clients")
        assert response.status_code == 200
        assert response.json() == {
            "items": [
                {
                    "id": str(laura.id),
                    "name": "Laura Gómez",
                    "email": "laura@correo.co",
                    "phone": "3009876543",
                    "photo": None,
                    "birthDate": "2001-07-15",
                    "notes": "Alergia a productos con fragancia.",
                    "registeredAt": "2025-11-24T15:00:00.000Z",
                }
            ],
            "page": 1,
            "pageSize": 20,
            "total": 1,
        }

    def test_only_lists_clients_by_name_as_in_spanish(self, admin_api, make_user):
        for name in ("Zoe Ríos", "andrés Molina", "Álvaro Pineda", "Óscar Peña", "Natalia Paz"):
            make_user("CLIENT", name=name)
        make_user(name="Sin Rol")
        assert names(admin_api.get("/v1/clients")) == [
            "Álvaro Pineda",
            "andrés Molina",
            "Natalia Paz",
            "Óscar Peña",
            "Zoe Ríos",
        ]

    def test_twenty_per_page(self, admin_api, make_user):
        for _ in range(22):
            make_user("CLIENT", name="Mismo Nombre")
        first = admin_api.get("/v1/clients").json()
        second = admin_api.get("/v1/clients?page=2").json()
        assert (len(first["items"]), len(second["items"]), first["total"]) == (20, 2, 22)
        assert len({item["id"] for item in first["items"] + second["items"]}) == 22
        assert admin_api.get("/v1/clients?page=3").json()["items"] == []
        assert_error(admin_api.get("/v1/clients?page=0"), 422, "VALIDATION")


class TestSearch:
    @pytest.mark.parametrize(
        "search",
        [
            "laura",
            "GOMEZ",
            "gómez",
            "gomez laura",
            "  lau   gom  ",
            "LAURA@correo",
            "98765",
            "gomez 3009876543 correo.co",
            "go\u0301mez",  # The accent as a separate character.
        ],
    )
    def test_finds_by_name_email_or_phone(self, admin_api, laura, client_user, search):
        response = admin_api.get("/v1/clients", {"search": search})
        assert names(response) == ["Laura Gómez"]

    @pytest.mark.parametrize("search", ["laura molina", "fragancia", "%", "_", "\\", "'"])
    def test_every_word_must_appear(self, admin_api, laura, client_user, search):
        assert names(admin_api.get("/v1/clients", {"search": search})) == []

    @pytest.mark.parametrize("search", ["", "   "])
    def test_without_words_lists_everyone(self, admin_api, laura, client_user, search):
        response = admin_api.get("/v1/clients", {"search": search})
        assert names(response) == ["Andrés Molina", "Laura Gómez"]

    def test_impossible_characters(self, admin_api, laura):
        assert_error(admin_api.get("/v1/clients?search=%00"), 422, "VALIDATION")


class TestDetail:
    def test_counts_only_completed_visits(self, admin_api, laura, make_appointment):
        for day, status in (
            ("2026-12-01", Status.COMPLETED),
            ("2026-12-12", Status.COMPLETED),
            ("2026-12-15", Status.CANCELED),
            ("2026-12-16", Status.PENDING),
        ):
            make_appointment(bogota(day, "08:00"), client=laura, status=status)
        make_appointment(bogota("2026-12-17", "08:00"), status=Status.COMPLETED)

        response = admin_api.get(f"/v1/clients/{laura.id}")
        assert response.status_code == 200
        [listed] = admin_api.get("/v1/clients?search=laura").json()["items"]
        assert response.json() == {
            **listed,
            "totalVisits": 2,
            "lastVisit": "2026-12-12T13:00:00.000Z",
        }

    def test_a_visit_counts_once_its_time_comes(self, admin_api, laura, make_appointment, clock):
        """An appointment can be completed early, but nobody came on a day still to come."""
        make_appointment(bogota("2026-12-12", "08:00"), client=laura, status=Status.COMPLETED)
        early = make_appointment(bogota("2026-12-30", "10:00"), client=laura)
        assert admin_api.post(f"/v1/appointments/{early.id}/complete").status_code == 200

        def visits():
            body = admin_api.get(f"/v1/clients/{laura.id}").json()
            return body["totalVisits"], body["lastVisit"]

        clock.set(bogota("2026-12-30", "09:59"))
        assert visits() == (1, "2026-12-12T13:00:00.000Z")
        clock.set(bogota("2026-12-30", "10:00"))
        assert visits() == (2, "2026-12-30T15:00:00.000Z")

    def test_without_visits(self, admin_api, laura):
        body = admin_api.get(f"/v1/clients/{laura.id}").json()
        assert (body["totalVisits"], body["lastVisit"]) == (0, None)

    def test_whoever_is_not_a_client_does_not_exist(self, admin_api, admin):
        for wrong in (admin.id, MISSING_ID, "client-1"):
            assert_error(admin_api.get(f"/v1/clients/{wrong}"), 404, "NOT_FOUND")
