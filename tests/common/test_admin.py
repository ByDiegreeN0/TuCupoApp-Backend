"""Django Admin: the business manages here what the app does not."""

from io import BytesIO

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import Client
from PIL import Image

from apps.accounts.models import Role, User
from apps.appointments.models import Appointment, BusinessHours
from apps.faq.models import FaqItem
from apps.services.models import Service
from tests.conftest import PASSWORD
from tests.helpers import assert_error, bogota


@pytest.fixture
def boss(db):
    return get_user_model().objects.create_superuser(
        "jefe@demo.co", PASSWORD, name="Jefe Demo", phone="3001112233"
    )


@pytest.fixture
def panel(boss):
    client = Client()
    client.force_login(boss)
    return client


def errors(response) -> dict:
    form = response.context and response.context.get("adminform")
    return dict(form.errors) if form else {}


def test_a_superuser_also_enters_the_app(boss, api):
    response = api.post("/v1/auth/sign-in", {"email": "jefe@demo.co", "password": PASSWORD})
    assert response.json()["roles"] == ["ADMIN"]


def test_createsuperuser_works_from_the_terminal(db, monkeypatch):
    monkeypatch.setenv("DJANGO_SUPERUSER_PASSWORD", PASSWORD)
    call_command(
        "createsuperuser",
        interactive=False,
        email="Nuevo@Demo.co",
        name="Nueva Persona",
        phone="3001112233",
        verbosity=0,
    )
    user = User.objects.get(email="nuevo@demo.co")
    assert user.is_superuser
    assert user.role_codes == ["ADMIN"]


def test_the_admin_role_of_the_app_does_not_open_django_admin(admin):
    client = Client()
    client.force_login(admin)
    assert client.get("/admin/").status_code == 302


def test_the_address_without_the_slash_works(client):
    assert client.get("/admin").headers["Location"] == "/admin/"


def test_every_page_opens(panel, make_appointment, service, client_user):
    appointment = make_appointment(bogota("2027-01-04", "10:00"))
    faq = FaqItem.objects.create(question="¿Cómo pago?", answer="En el local.")
    role = Role.objects.get(code="CLIENT")
    pages = {
        "accounts/user": client_user.pk,
        "accounts/role": role.pk,
        "services/service": service.pk,
        "appointments/appointment": appointment.pk,
        "appointments/businesshours": 1,
        "faq/faqitem": faq.pk,
    }
    assert panel.get("/admin/").status_code == 200
    for path, pk in pages.items():
        assert panel.get(f"/admin/{path}/").status_code == 200, path
        assert panel.get(f"/admin/{path}/{pk}/change/").status_code == 200, path
    assert panel.get("/admin/accounts/user/?q=Andrés").status_code == 200
    assert panel.get("/admin/appointments/appointment/?q=Andrés").status_code == 200


class TestRoles:
    def change(self, panel, role: Role, **changes):
        data = {
            "name": role.name,
            "permissions": [str(item.pk) for item in role.permissions.all()],
            **changes,
        }
        return panel.post(f"/admin/accounts/role/{role.pk}/change/", data)

    @pytest.mark.parametrize("code", ["ADMIN", "CLIENT"])
    def test_the_code_the_system_depends_on_never_changes(self, panel, code):
        role = Role.objects.get(code=code)
        response = self.change(panel, role, code="OTHER", name="Otro nombre")
        assert response.status_code == 302, errors(response)
        role.refresh_from_db()
        assert (role.code, role.name) == (code, "Otro nombre")

    @pytest.mark.parametrize("code", ["ADMIN", "CLIENT"])
    def test_the_ones_the_system_depends_on_are_not_deleted(self, panel, code):
        role = Role.objects.get(code=code)
        url = f"/admin/accounts/role/{role.pk}/delete/"
        assert panel.post(url, {"post": "yes"}).status_code == 403
        selected = {"action": "delete_selected", "_selected_action": [role.pk], "post": "yes"}
        panel.post("/admin/accounts/role/", selected)
        assert Role.objects.filter(code=code).exists()

    def test_their_permissions_do_change(self, panel, client_api):
        response = self.change(panel, Role.objects.get(code="CLIENT"), permissions=[])
        assert response.status_code == 302, errors(response)
        assert_error(client_api.get("/v1/faq"), 403, "FORBIDDEN")

    def test_a_new_one_is_created_and_deleted(self, panel):
        data = {"code": "RECEPCION", "name": "Recepción", "permissions": []}
        assert panel.post("/admin/accounts/role/add/", data).status_code == 302
        role = Role.objects.get(code="RECEPCION")
        url = f"/admin/accounts/role/{role.pk}/delete/"
        assert panel.post(url, {"post": "yes"}).status_code == 302
        assert not Role.objects.filter(code="RECEPCION").exists()


class TestAppointments:
    def test_are_read_only(self, panel, make_appointment):
        appointment = make_appointment(bogota("2027-01-04", "10:00"))
        base = "/admin/appointments/appointment/"
        assert panel.get(f"{base}add/").status_code == 403
        assert panel.post(f"{base}{appointment.pk}/change/", {"price": 1}).status_code == 403
        assert panel.post(f"{base}{appointment.pk}/delete/", {"post": "yes"}).status_code == 403
        assert Appointment.objects.get().price == 35000

    def test_neither_accounts_nor_services_with_appointments_are_deleted(
        self, panel, make_appointment, service, client_user
    ):
        make_appointment(bogota("2027-01-04", "10:00"))
        for path in (f"accounts/user/{client_user.pk}", f"services/service/{service.pk}"):
            panel.post(f"/admin/{path}/delete/", {"post": "yes"})
        assert Appointment.objects.exists()
        assert User.objects.filter(pk=client_user.pk).exists()
        assert Service.objects.exists()


class TestBusinessHours:
    URL = "/admin/appointments/businesshours/1/change/"

    def test_are_edited(self, panel, client_api):
        data = {
            "days": ["0", "6"],
            "opens_at": "09:00",
            "closes_at": "20:30",
            "slot_minutes": "15",
            "max_booking_days": "30",
        }
        response = panel.post(self.URL, data)
        assert response.status_code == 302, errors(response)
        assert client_api.get("/v1/business-hours").json() == {
            "days": [0, 6],
            "opensAt": "09:00",
            "closesAt": "20:30",
            "slotMinutes": 15,
            "maxBookingDays": 30,
        }

    @pytest.mark.parametrize(
        "change",
        [
            {"closes_at": "08:00"},
            {"slot_minutes": "0"},
            {"days": ["7"]},
            {"max_booking_days": "-1"},
        ],
    )
    def test_reject_what_makes_no_sense(self, panel, change):
        data = {
            "days": ["1"],
            "opens_at": "09:00",
            "closes_at": "18:00",
            "slot_minutes": "30",
            "max_booking_days": "90",
        }
        response = panel.post(self.URL, {**data, **change})
        assert response.status_code == 200
        assert errors(response)

    def test_there_is_always_exactly_one(self, panel):
        assert panel.get("/admin/appointments/businesshours/add/").status_code == 403
        response = panel.post(self.URL.replace("change", "delete"), {"post": "yes"})
        assert response.status_code == 403
        assert BusinessHours.objects.count() == 1


class TestAccounts:
    def change(self, panel, user, **changes):
        data = {
            "email": user.email,
            "name": user.name,
            "phone": user.phone,
            "notes": user.notes,
            "photo": user.photo,
            "birth_date": "",
            "is_active": "on",
            "roles": [str(role.pk) for role in user.roles.all()],
            **changes,
        }
        return panel.post(f"/admin/accounts/user/{user.pk}/change/", data)

    def test_the_internal_notes_are_edited(self, panel, client_user):
        response = self.change(panel, client_user, notes="Prefiere tijera.", phone="300 123 4567")
        assert response.status_code == 302, errors(response)
        client_user.refresh_from_db()
        assert (client_user.notes, client_user.phone) == ("Prefiere tijera.", "3001234567")

    def test_reject_malformed_data(self, panel, client_user, admin):
        assert "phone" in errors(self.change(panel, client_user, phone="123"))
        assert "email" in errors(self.change(panel, client_user, email="ADMIN@demo.co"))

    def test_one_is_created(self, panel, api):
        role = Role.objects.get(code="ADMIN")
        data = {
            "email": "Nueva@Demo.co",
            "name": "Nueva Persona",
            "phone": "3001234567",
            "roles": [str(role.pk)],
            "usable_password": "true",
            "password1": "Segura123",
            "password2": "Segura123",
        }
        response = panel.post("/admin/accounts/user/add/", data)
        assert response.status_code == 302, errors(response)
        signed_in = api.post(
            "/v1/auth/sign-in", {"email": "nueva@demo.co", "password": "Segura123"}
        )
        assert signed_in.json()["roles"] == ["ADMIN"]

    def test_a_new_password_closes_the_open_sessions(self, panel, client_user, client_api):
        data = {"usable_password": "true", "password1": "Nueva1234", "password2": "Nueva1234"}
        url = f"/admin/accounts/user/{client_user.pk}/password/"
        assert panel.post(url, data).status_code == 302
        assert_error(client_api.get("/v1/account"), 401, "UNAUTHENTICATED")
        client_user.refresh_from_db()
        assert client_user.check_password("Nueva1234")


class TestServices:
    def test_the_image_is_uploaded_like_from_the_app(self, panel, service):
        content = BytesIO()
        Image.new("RGB", (30, 30), "red").save(content, "PNG")
        data = {
            "name": "Corte clásico",
            "description": "",
            "duration": "45",
            "price": "35000",
            "active": "on",
            "image": "",
            "upload": SimpleUploadedFile("photo.png", content.getvalue(), "image/png"),
        }
        url = f"/admin/services/service/{service.pk}/change/"
        response = panel.post(url, data)
        assert response.status_code == 302, errors(response)
        service.refresh_from_db()
        assert service.image.startswith("images/")

        data["upload"] = SimpleUploadedFile("photo.png", b"fake", "image/png")
        assert "upload" in errors(panel.post(url, data))


class TestSignIn:
    def attempt(self, password="Otra12345"):
        return Client().post(
            "/admin/login/?next=/admin/", {"username": "jefe@demo.co", "password": password}
        )

    def test_has_the_same_limit_as_the_app(self, boss, clock, settings):
        settings.SIGN_IN_MAX_PER_ACCOUNT = 2
        assert self.attempt(PASSWORD).status_code == 302
        for _ in range(2):
            assert self.attempt().status_code == 200
        blocked = self.attempt(PASSWORD)
        assert blocked.status_code == 200
        assert "Demasiados intentos" in blocked.content.decode()
