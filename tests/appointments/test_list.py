import pytest

from apps.appointments.models import Action, AppointmentChange, Status
from tests.helpers import MISSING_ID, assert_error, bogota, iso

pytestmark = pytest.mark.usefixtures("clock")


def starts(response) -> list[str]:
    """Day and hour in UTC of each item, which is enough to tell them apart."""
    assert response.status_code == 200, response.content
    return [item["start"][8:16] for item in response.json()["items"]]


@pytest.fixture
def agenda(make_appointment, make_user):
    """Now it is Monday 28 at 9:10 a.m. in Bogota (14:10 UTC)."""
    return {
        "overdue": make_appointment(bogota("2026-12-26", "10:00")),
        "completed": make_appointment(bogota("2026-12-26", "12:00"), status=Status.COMPLETED),
        "ongoing": make_appointment(bogota("2026-12-28", "09:00")),
        "canceled": make_appointment(bogota("2026-12-29", "10:00"), status=Status.CANCELED),
        "next": make_appointment(bogota("2026-12-30", "10:00")),
        "foreign": make_appointment(bogota("2026-12-31", "10:00"), client=make_user("CLIENT")),
    }


def test_an_admin_sees_everyone_and_a_client_only_its_own(admin_api, client_api, agenda):
    assert admin_api.get("/v1/appointments").json()["total"] == 6
    own = client_api.get("/v1/appointments").json()
    assert own["total"] == 5
    assert {item["clientId"] for item in own["items"]} == {str(agenda["next"].client_id)}


def test_items_have_the_same_shape_as_the_detail(admin_api, agenda):
    [item] = admin_api.get("/v1/appointments?status=COMPLETED").json()["items"]
    assert item == admin_api.get(f"/v1/appointments/{agenda['completed'].id}").json()


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("", ["30T15:00", "29T15:00", "28T14:00", "26T17:00", "26T15:00"]),
        ("order=desc", ["30T15:00", "29T15:00", "28T14:00", "26T17:00", "26T15:00"]),
        ("order=asc", ["26T15:00", "26T17:00", "28T14:00", "29T15:00", "30T15:00"]),
        ("status=PENDING", ["30T15:00", "28T14:00", "26T15:00"]),
        ("status=CANCELED", ["29T15:00"]),
        # Pending ones that have not ended, including the one happening now.
        ("view=UPCOMING", ["30T15:00", "28T14:00"]),
        ("view=HISTORY", ["29T15:00", "26T17:00", "26T15:00"]),
        ("view=HISTORY&status=PENDING", ["26T15:00"]),
        # "from" is included and "to" is not.
        ("from=2026-12-28T14:00:00.000Z&to=2026-12-30T15:00:00.000Z", ["29T15:00", "28T14:00"]),
        ("status=&view=&from=&order=asc&to=2026-12-26T17:00:00.000Z", ["26T15:00"]),
    ],
)
def test_filters(client_api, agenda, query, expected):
    assert starts(client_api.get(f"/v1/appointments?{query}")) == expected


def test_the_upcoming_view_ends_with_the_appointment(client_api, agenda, clock):
    clock.set(bogota("2026-12-28", "09:44"))
    assert "28T14:00" in starts(client_api.get("/v1/appointments?view=UPCOMING"))
    clock.set(bogota("2026-12-28", "09:45"))
    assert "28T14:00" not in starts(client_api.get("/v1/appointments?view=UPCOMING"))
    assert "28T14:00" in starts(client_api.get("/v1/appointments?view=HISTORY"))


class TestByClient:
    def test_an_admin_filters_by_client(self, admin_api, agenda):
        foreign = agenda["foreign"]
        response = admin_api.get(f"/v1/appointments?clientId={foreign.client_id}")
        assert [item["id"] for item in response.json()["items"]] == [str(foreign.id)]
        assert admin_api.get(f"/v1/appointments?clientId={MISSING_ID}").json()["items"] == []
        response = admin_api.get("/v1/appointments?clientId=client-1")
        assert_error(response, 404, "NOT_FOUND")

    @pytest.mark.parametrize("wrong", [None, "client-1"])
    def test_a_client_gets_its_own_whatever_it_asks_for(self, client_api, agenda, wrong):
        wrong = wrong or agenda["foreign"].client_id
        assert client_api.get(f"/v1/appointments?clientId={wrong}").json()["total"] == 5


@pytest.mark.parametrize(
    "query",
    [
        "status=OTHER",
        "view=ALL",
        "order=up",
        "from=yesterday",
        "to=2026-12-28",
        "page=0",
        "page=-1",
        "page=x",
    ],
)
def test_malformed_filters(client_api, query):
    assert_error(client_api.get(f"/v1/appointments?{query}"), 422, "VALIDATION")


class TestPages:
    @pytest.fixture(autouse=True)
    def _many(self, make_appointment):
        for hour in range(23):
            make_appointment(bogota("2026-12-01", f"{hour:02d}:00"))

    def test_twenty_per_page(self, client_api):
        first = client_api.get("/v1/appointments").json()
        second = client_api.get("/v1/appointments?page=2").json()
        assert {key: first[key] for key in ("page", "pageSize", "total")} == {
            "page": 1,
            "pageSize": 20,
            "total": 23,
        }
        assert set(first) == {"items", "page", "pageSize", "total"}
        assert (len(first["items"]), len(second["items"]), second["page"]) == (20, 3, 2)
        ids = {item["id"] for item in first["items"] + second["items"]}
        assert len(ids) == 23

    @pytest.mark.parametrize("page", [3, 10**30])
    def test_out_of_range_is_empty(self, client_api, page):
        response = client_api.get(f"/v1/appointments?page={page}")
        assert response.status_code == 200
        assert response.json() == {"items": [], "page": page, "pageSize": 20, "total": 23}

    def test_the_queries_do_not_grow_with_the_items(
        self, admin_api, agenda, django_assert_max_num_queries
    ):
        for appointment in agenda.values():
            AppointmentChange.objects.create(
                appointment=appointment, date=appointment.start, action=Action.CREATED, author="A"
            )
        # Session, permissions, count, appointments and history.
        with django_assert_max_num_queries(5):
            assert len(admin_api.get("/v1/appointments").json()["items"]) == 20


def test_the_history_goes_from_oldest_to_newest(admin_api, make_appointment):
    appointment = make_appointment(bogota("2027-01-04", "10:00"))
    for action, day in ((Action.EDITED, "2026-12-27"), (Action.CREATED, "2026-12-20")):
        AppointmentChange.objects.create(
            appointment=appointment, date=bogota(day, "10:00"), action=action, author="A"
        )
    history = admin_api.get(f"/v1/appointments/{appointment.id}").json()["history"]
    assert [change["action"] for change in history] == ["CREATED", "EDITED"]


def test_the_author_is_kept_as_text(admin_api, client_user, service):
    """Changing the name later does not rewrite the history."""
    from apps.appointments.services import book_appointment

    appointment, _ = book_appointment(
        client=client_user,
        service_id=str(service.id),
        start=bogota("2027-01-04", "10:00"),
        description="",
    )
    client_user.name = "Otro Nombre"
    client_user.save()
    body = admin_api.get(f"/v1/appointments/{appointment.id}").json()
    assert body["history"][0]["author"] == "Andrés Molina"
    assert body["client"]["name"] == "Otro Nombre"
    assert body["start"] == iso(bogota("2027-01-04", "10:00"))
