"""Shared fixtures. Every test talks to a real PostgreSQL database."""

from datetime import UTC, datetime, timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import Role, User
from apps.accounts.services import open_session
from apps.appointments.models import Appointment, Status
from apps.businesses.models import Business
from apps.services.models import Service

# Monday, December 28, 2026, 9:10 a.m. in Bogota.
NOW = datetime(2026, 12, 28, 14, 10, tzinfo=UTC)
PASSWORD = "Segura123"


@pytest.fixture(autouse=True)
def _test_environment(settings, tmp_path):
    settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
    settings.MEDIA_ROOT = str(tmp_path / "media")
    settings.PUBLIC_BASE_URL = "http://192.168.1.10:8000"
    settings.STORAGES = {
        **settings.STORAGES,
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    }


@pytest.fixture
def clock(monkeypatch):
    """The server's clock: starts at NOW and moves only when the test says so."""

    class Clock:
        now = NOW

        def set(self, instant: datetime) -> None:
            self.now = instant.astimezone(UTC)  # Like the real one.

    instance = Clock()
    monkeypatch.setattr(timezone, "now", lambda: instance.now)
    return instance


@pytest.fixture
def make_business(db):
    """Open from Monday to Saturday, from 8 a.m. to 6 p.m., every half hour."""
    counter = 0

    def create(**fields) -> Business:
        nonlocal counter
        counter += 1
        data = {
            "code": f"NEGOCIO-{counter}",
            "name": f"Negocio {counter}",
            "mode": "DARK",
            "primary": "#d9202b",
            **fields,
        }
        return Business.objects.create(**data)

    return create


@pytest.fixture
def business(make_business):
    """The one everything belongs to, unless a test says otherwise."""
    return make_business(code="BARBERIA-CENTRAL", name="Barbería Central")


@pytest.fixture
def make_user(business):
    """Creates an account with the given roles and the password PASSWORD."""
    counter = 0

    def create(*roles: str, **fields) -> User:
        nonlocal counter
        counter += 1
        data = {
            "name": f"Persona {counter}",
            "email": f"persona{counter}@correo.co",
            "phone": "3001234567",
            "business": business,
            **fields,
        }
        user = User.objects.create_user(password=PASSWORD, **data)
        user.roles.set(Role.objects.filter(code__in=roles))
        return user

    return create


@pytest.fixture
def api():
    """A phone without a session."""
    return APIClient()


@pytest.fixture
def sign_in():
    """A phone with an open session for the given account."""

    def build(user: User) -> APIClient:
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {open_session(user)}")
        return client

    return build


@pytest.fixture
def admin(make_user):
    return make_user("ADMIN", name="Carolina Duarte", email="admin@demo.co")


@pytest.fixture
def client_user(make_user):
    return make_user("CLIENT", name="Andrés Molina", email="cliente@demo.co", phone="3066311418")


@pytest.fixture
def admin_api(admin, sign_in):
    return sign_in(admin)


@pytest.fixture
def client_api(client_user, sign_in):
    return sign_in(client_user)


@pytest.fixture
def make_service(business):
    def create(**fields) -> Service:
        data = {
            "name": "Corte clásico",
            "description": "Corte a tijera o máquina.",
            "duration": 45,
            "price": 35000,
            "business": business,
            **fields,
        }
        return Service.objects.create(**data)

    return create


@pytest.fixture
def service(make_service):
    return make_service()


@pytest.fixture
def any_minute(business):
    """The business offers every minute, to test the limits of the other rules."""
    Business.objects.update(slot_minutes=1)


@pytest.fixture
def make_appointment(client_user, service):
    """Saves an appointment directly, without going through the rules."""

    def create(start: datetime, **fields) -> Appointment:
        data = {
            "client": client_user,
            "service": service,
            "duration": 45,
            "price": 35000,
            "status": Status.PENDING,
            **fields,
        }
        data.setdefault("business", data["client"].business)
        data.setdefault("end", start + timedelta(minutes=data["duration"]))
        return Appointment.objects.create(start=start, **data)

    return create
