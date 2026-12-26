"""Django Admin: the business manages here what the app does not."""

from io import BytesIO

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import Client
from PIL import Image

from apps.accounts.models import Role, User
from apps.appointments.models import Appointment
from apps.businesses.models import Business
from apps.faq.models import FaqItem
from apps.services.models import Service
from tests.conftest import PASSWORD
from tests.helpers import assert_error, bogota

NOT_IMAGES = ["no es una imagen", "javascript:alert(1)", "images/../settings.py", "/foto.jpg"]
IMAGES = ["", f"images/{'ab' * 16}.png", "https://cdn.ejemplo.com/foto.jpg"]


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


def test_a_superuser_enters_the_app_once_it_has_a_business(boss, api, business):
    body = {"email": "jefe@demo.co", "password": PASSWORD}
    assert_error(api.post("/v1/auth/sign-in", body), 401, "INVALID_CREDENTIALS")
    boss.business = business
    boss.save()
    assert api.post("/v1/auth/sign-in", body).json()["roles"] == ["ADMIN"]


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


def test_every_page_opens(panel, make_appointment, service, client_user, business):
    appointment = make_appointment(bogota("2027-01-04", "10:00"))
    faq = FaqItem.objects.create(business=business, question="¿Cómo pago?", answer="En el local.")
    role = Role.objects.get(code="CLIENT")
    pages = {
        "accounts/user": client_user.pk,
        "accounts/role": role.pk,
        "services/service": service.pk,
        "appointments/appointment": appointment.pk,
        "businesses/business": business.pk,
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


class TestBusinesses:
    DATA = {
        "name": "Spa Rosa",
        "code": " spa-rosa ",
        "tagline": "",
        "logo": "",
        "mode": "LIGHT",
        "primary": "#DB2777",
        "days": ["6", "0"],
        "opens_at": "09:00",
        "closes_at": "20:30",
        "slot_minutes": "15",
        "max_booking_days": "30",
    }

    def add(self, panel, **changes):
        return panel.post("/admin/businesses/business/add/", {**self.DATA, **changes})

    def test_a_new_one_works_right_away(self, panel, api, make_user, sign_in):
        response = self.add(panel)
        assert response.status_code == 302, errors(response)
        theme = api.get("/v1/businesses/SPA-ROSA").json()["theme"]
        assert theme == {"mode": "LIGHT", "primary": "#db2777", "onPrimary": "#ffffff"}
        phone = sign_in(make_user("CLIENT", business=Business.objects.get(code="SPA-ROSA")))
        assert phone.get("/v1/business-hours").json() == {
            "days": [0, 6],
            "opensAt": "09:00",
            "closesAt": "20:30",
            "slotMinutes": 15,
            "maxBookingDays": 30,
        }

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("code", "SPA ROSA"),
            ("code", "SPÁ"),
            ("code", "-SPA"),
            ("code", "BARBERIA-CENTRAL"),
            ("name", ""),
            ("logo", "esto no es una url"),
            ("logo", "javascript:alert(1)"),
            ("mode", "BLUE"),
            ("primary", "rosado"),
            ("primary", ""),
            ("primary", "#facc15"),
            ("days", ["7"]),
            ("days", []),
            ("opens_at", "09:00:30"),
            ("closes_at", "20:30:01"),
            ("closes_at", "08:00"),
            ("slot_minutes", "0"),
            ("max_booking_days", "-1"),
        ],
    )
    def test_reject_what_makes_no_sense(self, panel, business, field, value):
        response = self.add(panel, **{field: value})
        assert response.status_code == 200
        problems = errors(response)
        assert problems
        assert field in problems or field == "slot_minutes"
        assert Business.objects.count() == 1

    def test_the_same_color_depends_on_the_background(self, panel):
        assert "más oscuro" in str(errors(self.add(panel, primary="#facc15"))["primary"])
        assert "más claro" in str(
            errors(self.add(panel, mode="DARK", primary="#1e1b4b"))["primary"]
        )
        assert self.add(panel, mode="DARK", primary="#facc15").status_code == 302

    def test_the_logo_is_uploaded(self, panel):
        content = BytesIO()
        Image.new("RGB", (30, 30), "red").save(content, "PNG")
        upload = SimpleUploadedFile("logo.png", content.getvalue(), "image/png")
        assert self.add(panel, upload=upload).status_code == 302
        assert Business.objects.get().logo.startswith("images/")

    def test_one_in_use_is_not_deleted(self, panel, business, service):
        url = f"/admin/businesses/business/{business.pk}/delete/"
        panel.post(url, {"post": "yes"})
        assert Business.objects.exists()


class TestAccounts:
    def change(self, panel, user, **changes):
        data = {
            "email": user.email,
            "name": user.name,
            "phone": user.phone,
            "notes": user.notes,
            "photo": user.photo,
            "birth_date": "",
            "business": str(user.business_id or ""),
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

    def test_the_photo_is_an_image_the_app_can_show(self, panel, client_user):
        for photo in NOT_IMAGES:
            assert "photo" in errors(self.change(panel, client_user, photo=photo))
        for photo in IMAGES:
            assert self.change(panel, client_user, photo=photo).status_code == 302
            client_user.refresh_from_db()
            assert client_user.photo == photo

    def test_one_is_created(self, panel, api, business):
        role = Role.objects.get(code="ADMIN")
        data = {
            "email": "Nueva@Demo.co",
            "name": "Nueva Persona",
            "phone": "3001234567",
            "business": str(business.pk),
            "roles": [str(role.pk)],
            "usable_password": "true",
            "password1": "Segura123",
            "password2": "Segura123",
        }
        response = panel.post("/admin/accounts/user/add/", data)
        assert response.status_code == 302, errors(response)
        signed_in = api.post(
            "/v1/auth/sign-in", {"email": "nueva@demo.co", "password": "Segura123"}
        ).json()
        assert (signed_in["roles"], signed_in["business"]["id"]) == (["ADMIN"], str(business.pk))

        # Forgetting it would leave the person outside of the app without knowing why.
        data = {**data, "email": "otra@demo.co", "business": ""}
        assert "business" in errors(panel.post("/admin/accounts/user/add/", data))

    def test_only_who_manages_the_platform_has_no_business(self, panel, client_user):
        assert "business" in errors(self.change(panel, client_user, business=""))
        assert self.change(panel, client_user, business="", is_staff="on").status_code == 302

    def test_with_appointments_it_does_not_change_business(
        self, panel, client_user, make_business, make_appointment
    ):
        other = make_business()
        assert self.change(panel, client_user, business=str(other.pk)).status_code == 302
        client_user.refresh_from_db()
        assert client_user.business == other
        make_appointment(bogota("2027-01-04", "10:00"), client=client_user)
        response = self.change(panel, client_user, business=str(make_business().pk))
        assert "business" in errors(response)
        assert self.change(panel, client_user, name="Otro nombre").status_code == 302

    def test_a_new_password_closes_the_open_sessions(self, panel, client_user, client_api):
        data = {"usable_password": "true", "password1": "Nueva1234", "password2": "Nueva1234"}
        url = f"/admin/accounts/user/{client_user.pk}/password/"
        assert panel.post(url, data).status_code == 302
        assert_error(client_api.get("/v1/account"), 401, "UNAUTHENTICATED")
        client_user.refresh_from_db()
        assert client_user.check_password("Nueva1234")


class TestServices:
    def change(self, panel, service, **changes):
        data = {
            "name": "Corte clásico",
            "description": "",
            "duration": "45",
            "price": "35000",
            "active": "on",
            "image": "",
            **changes,
        }
        return panel.post(f"/admin/services/service/{service.pk}/change/", data)

    def test_the_image_is_one_the_app_can_show(self, panel, service):
        for image in NOT_IMAGES:
            assert "image" in errors(self.change(panel, service, image=image))
        for image in IMAGES:
            assert self.change(panel, service, image=image).status_code == 302
            service.refresh_from_db()
            assert service.image == image

    def test_the_image_is_uploaded_like_from_the_app(self, panel, service):
        content = BytesIO()
        Image.new("RGB", (30, 30), "red").save(content, "PNG")
        upload = SimpleUploadedFile("photo.png", content.getvalue(), "image/png")
        response = self.change(panel, service, upload=upload)
        assert response.status_code == 302, errors(response)
        service.refresh_from_db()
        assert service.image.startswith("images/")
        assert service.business.code == "BARBERIA-CENTRAL"

        upload = SimpleUploadedFile("photo.png", b"fake", "image/png")
        assert "upload" in errors(self.change(panel, service, upload=upload))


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
