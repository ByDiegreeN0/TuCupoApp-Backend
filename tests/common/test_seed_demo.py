"""The sample data follows the same rules as the real data."""

from datetime import timedelta

import pytest
from django.core.files.storage import default_storage
from django.core.management import CommandError, call_command
from django.db.models import F
from django.utils import timezone

from apps.accounts.models import User
from apps.appointments.models import Appointment, AppointmentChange, Status
from apps.appointments.schedule import is_on_slot, is_within_business_hours
from apps.businesses.models import Business
from apps.faq.models import FaqItem
from apps.services.models import Service
from tests.helpers import bogota

SERVICES = [
    ("Corte clásico", 45, 35000),
    ("Corte y barba", 60, 52000),
    ("Afeitado con navaja", 30, 28000),
    ("Perfilado de cejas", 30, 15000),
    ("Color", 90, 95000),
    ("Corte infantil", 30, 25000),
]


@pytest.fixture
def seeded(db):
    call_command("seed_demo", verbosity=0)


def counts() -> list[int]:
    models = (Business, User, Service, Appointment, AppointmentChange, FaqItem)
    return [model.objects.count() for model in models]


@pytest.mark.parametrize(
    ("email", "password", "name", "role"),
    [
        ("admin@demo.co", "Admin123", "Carolina Duarte", "ADMIN"),
        ("cliente@demo.co", "Cliente123", "Andrés Molina", "CLIENT"),
        ("admin.spa@demo.co", "Admin123", "Marcela Ríos", "ADMIN"),
        ("cliente.spa@demo.co", "Cliente123", "Lucía Herrera", "CLIENT"),
    ],
)
def test_the_demo_accounts_sign_in(seeded, api, email, password, name, role):
    response = api.post("/v1/auth/sign-in", {"email": email, "password": password})
    assert response.status_code == 200
    assert (response.json()["user"]["name"], response.json()["roles"]) == (name, [role])


def test_services_come_with_their_image(seeded, admin_api_demo):
    found = admin_api_demo.get("/v1/services").json()
    assert [(item["name"], item["duration"], item["price"]) for item in found] == SERVICES
    for item in found:
        assert item["image"].startswith("http://192.168.1.10:8000/media/images/")


@pytest.fixture
def admin_api_demo(sign_in):
    return sign_in(User.objects.get(email="admin@demo.co"))


@pytest.mark.parametrize(
    ("code", "clients", "services", "questions"),
    [("BARBERIA-CENTRAL", 24, 6, 8), ("SPA-ROSA", 6, 4, 3)],
)
def test_amounts(seeded, code, clients, services, questions):
    business = Business.objects.get(code=code)
    assert business.accounts.filter(roles__code="CLIENT").count() == clients
    assert business.accounts.filter(roles__code="ADMIN").count() == 1
    assert (business.services.count(), business.faq.count()) == (services, questions)
    assert business.appointments.count() > 500


def test_nothing_is_shared_between_the_businesses(seeded):
    mixed = Appointment.objects.exclude(
        business=F("client__business"), service__business=F("business")
    )
    assert not mixed.exists()


def test_the_businesses_can_be_saved_in_django_admin(seeded):
    for business in Business.objects.all():
        business.full_clean()


def test_only_the_first_administrator_enters_django_admin(seeded):
    assert User.objects.get(is_staff=True).email == "admin@demo.co"


def test_covers_a_year_back_and_three_weeks_ahead(seeded):
    now = timezone.now()
    days = Appointment.objects.order_by("start").values_list("start", flat=True)
    assert now - timedelta(days=367) < days.first() < now - timedelta(days=355)
    assert now + timedelta(days=14) < days.last() < now + timedelta(days=23)


def test_every_appointment_fits_in_the_business_hours(seeded):
    """The database already guarantees that they do not overlap."""
    for appointment in Appointment.objects.select_related("business"):
        assert is_within_business_hours(appointment.start, appointment.end, appointment.business)
        assert is_on_slot(appointment.start, appointment.business)
        assert appointment.end - appointment.start == timedelta(minutes=appointment.duration)


def test_the_demo_client_has_exactly_two_upcoming(seeded, sign_in):
    api = sign_in(User.objects.get(email="cliente@demo.co"))
    assert api.get("/v1/appointments?view=UPCOMING").json()["total"] == 2
    assert api.get("/v1/appointments?view=HISTORY").json()["total"] > 5


def test_there_is_an_overdue_pending_one(seeded):
    overdue = Appointment.objects.filter(status=Status.PENDING, end__lt=timezone.now())
    assert overdue.count() == Business.objects.count()


def test_the_history_matches_the_status(seeded):
    assert not Appointment.objects.filter(updated_at__lt=F("created_at")).exists()
    assert not Appointment.objects.filter(updated_at__gt=timezone.now()).exists()
    for appointment in Appointment.objects.prefetch_related("history"):
        actions = [change.action for change in appointment.history.all()]
        expected = [] if appointment.status == Status.PENDING else [appointment.status]
        assert actions == ["CREATED", *expected]


def test_respects_a_new_code(seeded):
    Business.objects.filter(code="SPA-ROSA").update(code="SPA-NUEVO")
    before = counts()
    call_command("seed_demo", verbosity=0)
    assert counts() == before
    assert Business.objects.count() == 2


def test_running_it_again_does_not_duplicate(seeded):
    before, files = counts(), default_storage.listdir("images")[1]
    User.objects.filter(email="cliente@demo.co").update(name="Cambiado")
    call_command("seed_demo", verbosity=0)
    assert counts() == before
    assert default_storage.listdir("images")[1] == files
    # What was changed while trying the app is respected.
    assert User.objects.get(email="cliente@demo.co").name == "Cambiado"


@pytest.mark.usefixtures("clock")
def test_respects_the_appointments_that_already_exist(make_appointment, make_user):
    # As long as the whole day: the demo data has to go around it.
    make_appointment(bogota("2026-12-29", "08:00"), duration=600, client=make_user("CLIENT"))
    call_command("seed_demo", verbosity=0)
    day = Appointment.objects.filter(
        business__code="BARBERIA-CENTRAL",
        start__range=(bogota("2026-12-29", "00:00"), bogota("2026-12-30", "00:00")),
    ).exclude(status=Status.CANCELED)
    assert day.count() == 1
    assert Appointment.objects.count() > 1000


def test_refuses_to_run_in_production(db, settings):
    settings.IS_PRODUCTION = True
    with pytest.raises(CommandError, match="producción"):
        call_command("seed_demo", verbosity=0)
    assert not User.objects.exists()
