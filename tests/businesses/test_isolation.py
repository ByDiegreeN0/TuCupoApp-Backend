"""Two businesses in the same app: neither one sees or touches what belongs to the other."""

import json
from types import SimpleNamespace

import pytest

from apps.appointments.models import Appointment
from apps.faq.models import FaqItem
from apps.services.models import Service
from tests.helpers import MISSING_ID, assert_error, bogota, iso

MONDAY = "2027-01-04"
SERVICE = {
    "name": "Otro",
    "description": "",
    "image": None,
    "duration": 5,
    "price": 1,
    "active": True,
}

pytestmark = pytest.mark.usefixtures("clock")

# With the id of something of the other business. For administration and for a client.
BY_ID = [
    ("GET", "/services/<service>", None, "both"),
    ("PUT", "/services/<service>", SERVICE, "admin"),
    ("DELETE", "/services/<service>", None, "admin"),
    ("GET", "/appointments/<appointment>", None, "both"),
    ("PATCH", "/appointments/<appointment>", {"description": "Otra"}, "admin"),
    ("POST", "/appointments/<appointment>/complete", None, "admin"),
    ("POST", "/appointments/<appointment>/cancel", {"reason": ""}, "both"),
    ("GET", "/clients/<client>", None, "admin"),
    ("GET", f"/availability?day={MONDAY}&serviceId=<service>", None, "both"),
    (
        "POST",
        "/appointments",
        {"serviceId": "<service>", "start": iso(bogota(MONDAY, "15:00")), "description": ""},
        "client",
    ),
]
# Answer only what belongs to the business of the session.
OWN = [
    ("/services", "both"),
    ("/services?includeInactive=true", "admin"),
    ("/appointments", "both"),
    ("/appointments?clientId=<client>", "both"),
    ("/clients", "admin"),
    ("/clients?search=Persona", "admin"),
    ("/faq", "client"),
    ("/account", "both"),
    ("/auth/permissions", "both"),
]
# Have a test of their own below, or in other files.
OTHERS = {
    ("POST", "/services"),
    ("GET", "/business-hours"),
    ("GET", "/dashboard"),
    ("PUT", "/account"),
    ("POST", "/images"),
    ("POST", "/auth/sign-out"),
}


@pytest.fixture
def furnish(make_user, make_service, make_appointment, sign_in):
    """Everything a business has, ready to be looked for from another one."""

    def create(business) -> SimpleNamespace:
        client = make_user("CLIENT", business=business)
        admin = make_user("ADMIN", business=business)
        service = make_service(business=business)
        return SimpleNamespace(
            business=business,
            client=client,
            admin=admin,
            service=service,
            appointment=make_appointment(bogota(MONDAY, "10:00"), client=client, service=service),
            faq=FaqItem.objects.create(business=business, question="¿Cómo pago?", answer="Aquí."),
            phones={"admin": sign_in(admin), "client": sign_in(client)},
        )

    return create


@pytest.fixture
def barbershop(furnish, business):
    return furnish(business)


@pytest.fixture
def spa(furnish, make_business):
    return furnish(make_business(code="SPA-ROSA", name="Spa Rosa"))


def aim(value, target):
    """The same text or body, with the ids of the target."""
    text = json.dumps(value)
    for name in ("service", "appointment", "client"):
        text = text.replace(f"<{name}>", str(getattr(target, name).id))
    return json.loads(text)


def phones(place, who: str):
    return [place.phones[name] for name in (("admin", "client") if who == "both" else (who,))]


def ids(place) -> set[str]:
    return {
        str(getattr(place, name).id)
        for name in ("business", "client", "admin", "service", "appointment", "faq")
    }


def everything() -> list:
    models = (Service, Appointment, FaqItem)
    return [list(model.objects.order_by("id").values()) for model in models]


@pytest.mark.parametrize(
    ("method", "path", "body", "who"), BY_ID, ids=[f"{item[0]} {item[1]}" for item in BY_ID]
)
def test_what_belongs_to_another_does_not_exist(barbershop, spa, method, path, body, who):
    before = everything()
    for phone in phones(barbershop, who):
        content = json.dumps(aim(body, spa)) if body else ""
        response = phone.generic(method, f"/v1{aim(path, spa)}", content, "application/json")
        assert_error(response, 404, "NOT_FOUND")
    assert everything() == before


@pytest.mark.parametrize(("path", "who"), OWN, ids=[path for path, _ in OWN])
def test_lists_only_what_is_its_own(barbershop, spa, path, who):
    for own, other in ((barbershop, spa), (spa, barbershop)):
        for phone in phones(own, who):
            response = phone.get(f"/v1{aim(path, other)}")
            assert response.status_code == 200, response.content
            text = response.content.decode()
            assert not [item for item in ids(other) if item in text]
            if "<" not in path or phone is own.phones["client"]:
                assert [item for item in ids(own) if item in text]


def test_every_route_is_covered_here():
    """A new route must be added to one of the lists."""
    from apps.accounts.views import SignInView, SignUpView
    from apps.businesses.views import BusinessView
    from config.urls import api_urlpatterns

    def plain(path: str) -> str:
        path = path.split("?")[0]
        for name in ("service", "appointment", "client"):
            path = path.replace(f"<{name}>", MISSING_ID)
        return path

    covered = {(method, plain(path)) for method, path, _, _ in BY_ID}
    covered |= {("GET", plain(path)) for path, _ in OWN} | OTHERS
    declared = set()
    for pattern in api_urlpatterns:
        view = pattern.callback.view_class
        if view in {SignInView, SignUpView, BusinessView}:
            continue
        path = "/" + str(pattern.pattern).replace("<str:id>", MISSING_ID)
        declared |= {(method, path) for method in view.access}
    assert declared == covered


def test_an_appointment_is_not_moved_to_the_service_of_another(barbershop, spa):
    path = f"/v1/appointments/{barbershop.appointment.id}"
    body = {"serviceId": str(spa.service.id)}
    assert_error(barbershop.phones["admin"].patch(path, body), 404, "NOT_FOUND")


def test_the_availability_does_not_reveal_the_appointment_of_another(barbershop, spa):
    path = f"/v1/availability?day={MONDAY}&serviceId={barbershop.service.id}"
    path += f"&excludeAppointmentId={spa.appointment.id}"
    for phone in barbershop.phones.values():
        assert_error(phone.get(path), 404, "NOT_FOUND")


def test_a_new_service_belongs_to_the_business_that_creates_it(barbershop, spa):
    body = {**SERVICE, "businessId": str(spa.business.id), "business": str(spa.business.id)}
    created = barbershop.phones["admin"].post("/v1/services", body)
    assert created.status_code == 201
    assert Service.objects.get(id=created.json()["id"]).business == barbershop.business


class TestAgenda:
    """Each business has its own."""

    def book(self, place, time: str):
        body = {
            "serviceId": str(place.service.id),
            "start": iso(bogota(MONDAY, time)),
            "description": "",
        }
        return place.phones["client"].post("/v1/appointments", body)

    def free(self, place) -> list[str]:
        path = f"/v1/availability?day={MONDAY}&serviceId={place.service.id}"
        return place.phones["client"].get(path).json()

    def test_the_same_time_is_booked_in_both(self, barbershop, spa):
        first = self.book(barbershop, "15:00")
        assert first.status_code == 201
        saved = Appointment.objects.get(id=first.json()["id"])
        assert saved.business == barbershop.business
        assert iso(bogota(MONDAY, "15:00")) not in self.free(barbershop)
        assert iso(bogota(MONDAY, "15:00")) in self.free(spa)
        assert self.book(spa, "15:00").status_code == 201

    def test_inside_each_one_they_still_do_not_overlap(self, barbershop, spa, make_user, sign_in):
        assert self.book(spa, "15:00").status_code == 201
        spa.phones["client"] = sign_in(make_user("CLIENT", business=spa.business))
        assert_error(self.book(spa, "15:30"), 409, "SCHEDULE_CONFLICT")

    def test_each_one_has_its_hours(self, barbershop, spa):
        spa.business.closes_at = "12:00"
        spa.business.save()
        assert spa.phones["client"].get("/v1/business-hours").json()["closesAt"] == "12:00"
        assert barbershop.phones["client"].get("/v1/business-hours").json()["closesAt"] == "18:00"
        assert_error(self.book(spa, "15:00"), 422, "OUTSIDE_BUSINESS_HOURS")
        assert self.book(barbershop, "15:00").status_code == 201
        assert max(self.free(spa)) < iso(bogota(MONDAY, "12:00")) < max(self.free(barbershop))


def test_the_dashboard_counts_only_its_own(barbershop, spa, make_appointment):
    make_appointment(bogota(MONDAY, "12:00"), client=spa.client, service=spa.service)
    period = f"from={iso(bogota(MONDAY, '00:00'))}&to={iso(bogota('2027-01-05', '00:00'))}"
    path = f"/v1/dashboard?{period}&grouping=HOUR"
    assert barbershop.phones["admin"].get(path).json()["totals"]["booked"] == 1
    assert spa.phones["admin"].get(path).json()["totals"]["booked"] == 2
