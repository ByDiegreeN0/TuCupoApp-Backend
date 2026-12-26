"""What the app knows about a business, before and after signing in."""

import pytest

from apps.accounts.models import User
from tests.conftest import NOW, PASSWORD
from tests.helpers import assert_error


@pytest.fixture
def spa(make_business):
    return make_business(
        code="SPA-ROSA",
        name="Spa Rosa",
        tagline="Un rato para ti",
        logo=f"images/{'ab' * 16}.png",
        mode="LIGHT",
        primary="#db2777",
    )


def described(business) -> dict:
    return {
        "id": str(business.id),
        "code": "SPA-ROSA",
        "name": "Spa Rosa",
        "tagline": "Un rato para ti",
        "logo": f"http://192.168.1.10:8000/media/images/{'ab' * 16}.png",
        "theme": {"mode": "LIGHT", "primary": "#db2777", "onPrimary": "#ffffff"},
    }


class TestLookUp:
    def test_needs_no_session(self, api, spa):
        response = api.get("/v1/businesses/SPA-ROSA")
        assert response.status_code == 200
        assert response.json() == described(spa)

    @pytest.mark.parametrize("typed", ["spa-rosa", "Spa-Rosa", "%20SPA-ROSA%20"])
    def test_forgives_how_it_was_typed(self, api, spa, typed):
        assert api.get(f"/v1/businesses/{typed}").json()["id"] == str(spa.id)

    @pytest.mark.parametrize(
        "typed", ["SPA", "SPA-ROSA-2", "%00", "ñ", "a" * 500, "%25", "SPA%0aROSA"]
    )
    def test_an_unknown_code_does_not_exist(self, api, spa, typed):
        assert_error(api.get(f"/v1/businesses/{typed}"), 404, "NOT_FOUND")

    def test_empty_values_have_the_shape_of_the_contract(self, api, make_business):
        make_business(code="VACIO", tagline="", logo="")
        body = api.get("/v1/businesses/VACIO").json()
        assert (body["tagline"], body["logo"]) == ("", None)

    def test_is_limited_so_codes_are_not_guessed(self, api, spa, clock, settings):
        settings.BUSINESS_LOOKUP_MAX_PER_IP = 2
        for _ in range(2):
            assert_error(api.get("/v1/businesses/OTRO"), 404, "NOT_FOUND")
        blocked = api.get("/v1/businesses/SPA-ROSA")
        assert_error(blocked, 429, "RATE_LIMITED")
        assert blocked["Retry-After"]
        clock.set(NOW + settings.RATE_LIMIT_WINDOW)
        assert api.get("/v1/businesses/SPA-ROSA").status_code == 200

    @pytest.mark.parametrize("method", ["POST", "PUT", "DELETE", "OPTIONS"])
    def test_other_methods_do_not_exist(self, api, spa, method):
        assert_error(api.generic(method, "/v1/businesses/SPA-ROSA"), 404, "NOT_FOUND")


class TestSession:
    def test_comes_with_the_session_and_its_permissions(self, api, spa, make_user, sign_in):
        user = make_user("CLIENT", business=spa, email="cliente@spa.co")
        body = {"email": "cliente@spa.co", "password": PASSWORD}
        assert api.post("/v1/auth/sign-in", body).json()["business"] == described(spa)
        assert sign_in(user).get("/v1/auth/permissions").json()["business"] == described(spa)

    def test_new_colors_reach_the_open_sessions(self, spa, make_user, sign_in):
        phone = sign_in(make_user("CLIENT", business=spa))
        spa.primary = "#0F766E"
        spa.save()
        theme = phone.get("/v1/auth/permissions").json()["business"]["theme"]
        assert theme == {"mode": "LIGHT", "primary": "#0f766e", "onPrimary": "#ffffff"}

    def test_an_account_without_a_business_does_not_enter_the_app(self, api, make_user, sign_in):
        """The one that manages the platform only uses Django Admin."""
        user = make_user("ADMIN", business=None, email="plataforma@demo.co")
        body = {"email": "plataforma@demo.co", "password": PASSWORD}
        assert_error(api.post("/v1/auth/sign-in", body), 401, "INVALID_CREDENTIALS")
        assert_error(sign_in(user).get("/v1/auth/permissions"), 401, "UNAUTHENTICATED")


class TestSignUp:
    BODY = {
        "name": "Laura Gómez",
        "email": "laura@correo.co",
        "phone": "3001234567",
        "password": "Segura123",
        "businessCode": " spa-rosa ",
    }

    def test_joins_the_business_of_the_code(self, api, business, spa):
        response = api.post("/v1/auth/sign-up", self.BODY)
        assert response.status_code == 201
        assert response.json()["business"] == described(spa)
        assert User.objects.get(email="laura@correo.co").business == spa

    def test_an_unknown_code_creates_nothing(self, api, spa):
        response = api.post("/v1/auth/sign-up", {**self.BODY, "businessCode": "OTRO"})
        assert_error(response, 404, "NOT_FOUND")
        assert not User.objects.exists()

    def test_the_code_is_checked_before_the_email(self, api, spa, make_user):
        make_user("CLIENT", email="laura@correo.co")
        response = api.post("/v1/auth/sign-up", {**self.BODY, "businessCode": "OTRO"})
        assert_error(response, 404, "NOT_FOUND")
        assert_error(api.post("/v1/auth/sign-up", self.BODY), 409, "EMAIL_IN_USE")

    @pytest.mark.parametrize("code", ["", "  ", None, 5, "nul\x00", ["SPA-ROSA"]])
    def test_the_code_is_required(self, api, spa, code):
        response = api.post("/v1/auth/sign-up", {**self.BODY, "businessCode": code})
        assert_error(response, 422, "VALIDATION")


@pytest.mark.parametrize("path", ["/v1/auth/sign-in", "/v1/auth/sign-up"])
def test_options_does_not_exist_in_public_routes(api, db, path):
    assert_error(api.options(path), 404, "NOT_FOUND")
