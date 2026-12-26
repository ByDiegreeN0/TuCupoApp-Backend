import pytest

from tests.helpers import assert_error

DATA = {
    "name": "Andrés Molina",
    "phone": "3066311418",
    "photo": None,
    "birthDate": "2001-07-15",
}

pytestmark = pytest.mark.usefixtures("clock")


def test_answers_the_account_without_the_internal_notes(client_api, client_user):
    client_user.notes = "Llega tarde."
    client_user.save()
    response = client_api.get("/v1/account")
    assert response.status_code == 200
    assert response.json() == {
        "id": str(client_user.id),
        "name": "Andrés Molina",
        "email": "cliente@demo.co",
        "phone": "3066311418",
        "photo": None,
        "birthDate": None,
    }


def test_updates_it(client_api, client_user):
    body = {
        "name": " Andrés  M. ",
        "phone": "300 111 2233",
        "photo": "https://cdn.ejemplo.com/a.jpg",
        "birthDate": "2001-07-15",
    }
    response = client_api.put("/v1/account", body)
    assert response.status_code == 200
    assert response.json() == {
        "id": str(client_user.id),
        "name": "Andrés  M.",
        "email": "cliente@demo.co",
        "phone": "3001112233",
        "photo": "https://cdn.ejemplo.com/a.jpg",
        "birthDate": "2001-07-15",
    }
    assert client_api.get("/v1/account").json() == response.json()


def test_removes_the_photo_and_the_date(client_api):
    client_api.put("/v1/account", {**DATA, "photo": "https://cdn.ejemplo.com/a.jpg"})
    body = client_api.put("/v1/account", {**DATA, "photo": None, "birthDate": None}).json()
    assert (body["photo"], body["birthDate"]) == (None, None)


def test_what_is_not_editable_is_ignored(client_api, client_user, admin):
    client_user.notes = "Llega tarde."
    client_user.save()
    extra = {
        "id": str(admin.id),
        "email": "otro@demo.co",
        "notes": "",
        "roles": ["ADMIN"],
        "password": "Nueva1234",
        "isStaff": True,
    }
    response = client_api.put("/v1/account", {**DATA, **extra})
    assert response.json()["email"] == "cliente@demo.co"
    client_user.refresh_from_db()
    assert client_user.notes == "Llega tarde."
    assert client_user.role_codes == ["CLIENT"]
    assert client_user.check_password("Segura123")


@pytest.mark.parametrize("day", ["1900-01-01", "2026-12-28"])
def test_accepts_the_limits_of_the_birth_date(client_api, day):
    assert client_api.put("/v1/account", {**DATA, "birthDate": day}).json()["birthDate"] == day


def test_today_is_the_day_in_bogota(client_api, clock):
    from tests.helpers import bogota

    clock.set(bogota("2026-12-28", "20:00"))  # Already the 29th in UTC.
    response = client_api.put("/v1/account", {**DATA, "birthDate": "2026-12-29"})
    assert_error(response, 422, "VALIDATION")


@pytest.mark.parametrize(
    "change",
    [
        {"name": "Al"},
        {"name": "a" * 81},
        {"name": None},
        {"phone": "123"},
        {"phone": None},
        {"photo": "file:///data/photo.jpg"},
        {"photo": "https://cdn.ejemplo.com/" + "a" * 500},
        {"birthDate": "1899-12-31"},
        {"birthDate": "2026-12-29"},
        {"birthDate": "2001-02-30"},
        {"birthDate": "15/07/2001"},
        {"birthDate": ""},
        {"birthDate": 20010715},
    ],
)
def test_rejects_malformed_data(client_api, change):
    assert_error(client_api.put("/v1/account", {**DATA, **change}), 422, "VALIDATION")


@pytest.mark.parametrize("missing", list(DATA))
def test_every_field_is_required(client_api, missing):
    body = {key: value for key, value in DATA.items() if key != missing}
    assert_error(client_api.put("/v1/account", body), 422, "VALIDATION")
