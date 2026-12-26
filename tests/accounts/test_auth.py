"""Sign in, sign up, session and sign out."""

import hashlib
import json
from datetime import timedelta

import pytest

from apps.accounts.models import SessionToken, User
from tests.conftest import NOW, PASSWORD
from tests.helpers import assert_error

ADMIN_PERMISSIONS = [
    "dashboard.read",
    "clients.read",
    "services.read",
    "services.write",
    "appointments.read",
    "appointments.write",
    "account.read",
    "account.write",
]
CLIENT_PERMISSIONS = [
    "services.read",
    "appointments.own.read",
    "appointments.own.create",
    "appointments.own.cancel",
    "account.read",
    "account.write",
    "faq.read",
]
NEW_ACCOUNT = {
    "name": "Laura Gómez",
    "email": "laura@correo.co",
    "phone": "3001234567",
    "password": "Segura123",
    "businessCode": "BARBERIA-CENTRAL",
}


def bearer(api, token):
    api.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    return api


class TestSignIn:
    def test_answers_token_user_roles_and_permissions(self, api, client_user):
        response = api.post("/v1/auth/sign-in", {"email": "cliente@demo.co", "password": PASSWORD})
        assert response.status_code == 200
        body = response.json()
        token = body.pop("token")
        assert len(token) >= 40
        assert body.pop("business")["code"] == "BARBERIA-CENTRAL"
        assert body == {
            "user": {
                "id": str(client_user.id),
                "name": "Andrés Molina",
                "email": "cliente@demo.co",
                "phone": "3066311418",
                "photo": None,
            },
            "roles": ["CLIENT"],
            "permissions": CLIENT_PERMISSIONS,
        }

    def test_an_admin_receives_its_permissions(self, api, admin):
        body = api.post("/v1/auth/sign-in", {"email": "admin@demo.co", "password": PASSWORD}).json()
        assert body["roles"] == ["ADMIN"]
        assert body["permissions"] == ADMIN_PERMISSIONS

    def test_ignores_case_and_spaces_in_the_email(self, api, client_user):
        response = api.post(
            "/v1/auth/sign-in", {"email": "  Cliente@DEMO.co ", "password": PASSWORD}
        )
        assert response.status_code == 200

    def test_does_not_reveal_which_part_was_wrong(self, api, client_user):
        wrong_password = api.post(
            "/v1/auth/sign-in", {"email": "cliente@demo.co", "password": "Otra12345"}
        )
        unknown_email = api.post(
            "/v1/auth/sign-in", {"email": "nadie@demo.co", "password": PASSWORD}
        )
        assert_error(wrong_password, 401, "INVALID_CREDENTIALS")
        assert_error(unknown_email, 401, "INVALID_CREDENTIALS")
        assert wrong_password.json() == unknown_email.json()

    def test_a_disabled_account_cannot_enter(self, api, client_user):
        client_user.is_active = False
        client_user.save()
        response = api.post("/v1/auth/sign-in", {"email": "cliente@demo.co", "password": PASSWORD})
        assert_error(response, 401, "INVALID_CREDENTIALS")

    @pytest.mark.parametrize(
        "body",
        [
            {},
            {"email": "cliente@demo.co"},
            {"password": PASSWORD},
            {"email": "", "password": PASSWORD},
            {"email": "cliente@demo.co", "password": ""},
            {"email": "not-an-email", "password": PASSWORD},
            {"email": None, "password": PASSWORD},
            {"email": 5, "password": PASSWORD},
            {"email": "cliente@demo.co", "password": 12345678},
            {"email": "cliente@demo.co", "password": "nul\x00"},
        ],
    )
    def test_requires_both_fields(self, api, db, body):
        assert_error(api.post("/v1/auth/sign-in", body), 422, "VALIDATION")

    def test_a_stale_token_does_not_get_in_the_way(self, api, client_user):
        response = bearer(api, "old").post(
            "/v1/auth/sign-in", {"email": "cliente@demo.co", "password": PASSWORD}
        )
        assert response.status_code == 200

    def test_a_password_keeps_its_spaces(self, api, client_user):
        client_user.set_password(" Clave 123 ")
        client_user.save()
        ok = {"email": "cliente@demo.co", "password": " Clave 123 "}
        trimmed = {"email": "cliente@demo.co", "password": "Clave 123"}
        assert api.post("/v1/auth/sign-in", ok).status_code == 200
        assert_error(api.post("/v1/auth/sign-in", trimmed), 401, "INVALID_CREDENTIALS")


class TestSignUp:
    def test_creates_a_client_with_an_open_session(self, api, business):
        response = api.post("/v1/auth/sign-up", NEW_ACCOUNT)
        assert response.status_code == 201
        body = response.json()
        user = User.objects.get(email="laura@correo.co")
        assert body["user"] == {
            "id": str(user.id),
            "name": "Laura Gómez",
            "email": "laura@correo.co",
            "phone": "3001234567",
            "photo": None,
        }
        assert body["roles"] == ["CLIENT"]
        assert body["permissions"] == CLIENT_PERMISSIONS
        assert set(body) == {"token", "user", "roles", "permissions", "business"}
        assert bearer(api, body["token"]).get("/v1/auth/permissions").status_code == 200

    def test_ignores_any_role_received(self, api, business):
        body = {
            **NEW_ACCOUNT,
            "role": "ADMIN",
            "roles": ["ADMIN"],
            "permissions": ADMIN_PERMISSIONS,
            "is_staff": True,
            "isStaff": True,
            "is_superuser": True,
        }
        response = api.post("/v1/auth/sign-up", body)
        assert response.json()["roles"] == ["CLIENT"]
        user = User.objects.get(email="laura@correo.co")
        assert not user.is_staff
        assert not user.is_superuser

    def test_cleans_what_was_typed(self, api, business):
        body = {
            "name": "  Laura Gómez ",
            "email": " Laura@Correo.CO ",
            "phone": "300 123 4567",
            "password": "Segura123",
            "businessCode": " barberia-central ",
        }
        user = api.post("/v1/auth/sign-up", body).json()["user"]
        assert (user["name"], user["email"], user["phone"]) == (
            "Laura Gómez",
            "laura@correo.co",
            "3001234567",
        )

    def test_the_email_is_not_repeated(self, api, client_user):
        body = {**NEW_ACCOUNT, "email": "CLIENTE@demo.co"}
        assert_error(api.post("/v1/auth/sign-up", body), 409, "EMAIL_IN_USE")

    def test_two_sign_ups_at_once_do_not_repeat_the_email(self, api, client_user, monkeypatch):
        """The database has the last word when the check came too early."""
        monkeypatch.setattr("apps.accounts.services.email_in_use", lambda email: False)
        body = {**NEW_ACCOUNT, "email": "cliente@demo.co"}
        assert_error(api.post("/v1/auth/sign-up", body), 409, "EMAIL_IN_USE")

    @pytest.mark.parametrize(
        "change",
        [
            {"name": "Al"},
            {"name": "  A  "},
            {"name": "a" * 81},
            {"name": None},
            {"email": "laura"},
            {"email": "laura@@correo.co"},
            {"phone": "300123456"},
            {"phone": "30012345678"},
            {"phone": "300-123-4567"},
            {"phone": "٣٠٠١٢٣٤٥٦٧"},
            {"phone": 3001234567},
            {"password": "Corta1"},
            {"password": "sololetras"},
            {"password": "1234567890"},
            {"password": "a1" * 100},
        ],
    )
    def test_rejects_malformed_data(self, api, business, change):
        assert_error(api.post("/v1/auth/sign-up", {**NEW_ACCOUNT, **change}), 422, "VALIDATION")
        assert not User.objects.exists()

    @pytest.mark.parametrize("missing", ["name", "email", "phone", "password", "businessCode"])
    def test_every_field_is_required(self, api, business, missing):
        body = {key: value for key, value in NEW_ACCOUNT.items() if key != missing}
        assert_error(api.post("/v1/auth/sign-up", body), 422, "VALIDATION")

    @pytest.mark.parametrize("name", ["Ana", "a" * 80])
    def test_accepts_the_limits_of_the_name(self, api, business, name):
        assert api.post("/v1/auth/sign-up", {**NEW_ACCOUNT, "name": name}).status_code == 201

    def test_the_password_is_stored_hashed(self, api, business):
        api.post("/v1/auth/sign-up", NEW_ACCOUNT)
        user = User.objects.get()
        assert "Segura123" not in user.password
        assert user.check_password("Segura123")


class TestPermissions:
    def test_answers_the_same_as_sign_in_without_the_token(self, api, client_user):
        signed_in = api.post(
            "/v1/auth/sign-in", {"email": "cliente@demo.co", "password": PASSWORD}
        ).json()
        token = signed_in.pop("token")
        response = bearer(api, token).get("/v1/auth/permissions")
        assert response.status_code == 200
        assert response.json() == signed_in

    def test_a_change_of_role_applies_to_open_sessions(self, client_api, client_user):
        client_user.roles.clear()
        body = client_api.get("/v1/auth/permissions").json()
        assert (body["roles"], body["permissions"]) == ([], [])
        assert_error(client_api.get("/v1/faq"), 403, "FORBIDDEN")


class TestSession:
    def test_requires_a_token(self, api, db):
        assert_error(api.get("/v1/auth/permissions"), 401, "UNAUTHENTICATED")

    @pytest.mark.parametrize(
        "header",
        ["Bearer", "Bearer ", "Bearer made-up", "Bearer a b", "Basic YTpi", "made-up", "Bearer ñ"],
    )
    def test_an_invalid_header_is_not_a_session(self, api, db, header):
        response = api.get("/v1/auth/permissions", HTTP_AUTHORIZATION=header)
        assert_error(response, 401, "UNAUTHENTICATED")

    def test_only_the_hash_of_the_token_is_stored(self, api, client_user):
        token = api.post(
            "/v1/auth/sign-in", {"email": "cliente@demo.co", "password": PASSWORD}
        ).json()["token"]
        stored = SessionToken.objects.get()
        assert stored.token_hash == hashlib.sha256(token.encode()).hexdigest()
        assert token not in json.dumps(SessionToken.objects.values().get(), default=str)

    def test_expires_after_the_configured_time(self, client_user, sign_in, clock, settings):
        settings.SESSION_TOKEN_LIFETIME = timedelta(days=30)
        api = sign_in(client_user)
        clock.set(NOW + timedelta(days=30) - timedelta(seconds=1))
        assert api.get("/v1/auth/permissions").status_code == 200
        clock.set(NOW + timedelta(days=30))
        assert_error(api.get("/v1/auth/permissions"), 401, "UNAUTHENTICATED")

    def test_signing_in_clears_the_expired_ones(self, client_user, sign_in, clock):
        sign_in(client_user)
        clock.set(NOW + timedelta(days=31))
        sign_in(client_user)
        assert SessionToken.objects.count() == 1

    def test_disabling_an_account_closes_its_sessions(self, client_api, client_user):
        client_user.is_active = False
        client_user.save()
        assert_error(client_api.get("/v1/auth/permissions"), 401, "UNAUTHENTICATED")


class TestSignOut:
    def test_closes_only_the_session_used(self, client_user, sign_in):
        phone, tablet = sign_in(client_user), sign_in(client_user)
        response = phone.post("/v1/auth/sign-out")
        assert (response.status_code, response.content) == (204, b"")
        assert_error(phone.get("/v1/auth/permissions"), 401, "UNAUTHENTICATED")
        assert_error(phone.post("/v1/auth/sign-out"), 401, "UNAUTHENTICATED")
        assert tablet.get("/v1/auth/permissions").status_code == 200


class TestRateLimit:
    def attempt(self, api, email="cliente@demo.co", password="Otra12345", ip="10.0.0.1"):
        return api.post("/v1/auth/sign-in", {"email": email, "password": password}, REMOTE_ADDR=ip)

    def test_sign_in_stops_after_too_many_attempts(self, api, client_user, clock, settings):
        settings.SIGN_IN_MAX_PER_ACCOUNT = 3
        for _ in range(3):
            assert_error(self.attempt(api), 401, "INVALID_CREDENTIALS")
        blocked = self.attempt(api, password=PASSWORD)
        assert_error(blocked, 429, "RATE_LIMITED")
        assert 0 < int(blocked["Retry-After"]) <= 900
        # Another person on the same network is not blocked, nor the owner elsewhere.
        assert_error(self.attempt(api, email="otra@demo.co"), 401, "INVALID_CREDENTIALS")
        assert self.attempt(api, password=PASSWORD, ip="10.0.0.2").status_code == 200

        clock.set(NOW + settings.RATE_LIMIT_WINDOW)
        assert self.attempt(api, password=PASSWORD).status_code == 200

    def test_a_successful_sign_in_starts_the_count_again(self, api, client_user, clock, settings):
        settings.SIGN_IN_MAX_PER_ACCOUNT = 2
        for _ in range(3):
            assert_error(self.attempt(api), 401, "INVALID_CREDENTIALS")
            assert self.attempt(api, password=PASSWORD).status_code == 200

    def test_sign_in_is_limited_by_address_too(self, api, db, clock, settings):
        settings.SIGN_IN_MAX_PER_IP = 3
        for number in range(3):
            response = self.attempt(api, email=f"persona{number}@demo.co")
            assert_error(response, 401, "INVALID_CREDENTIALS")
        assert_error(self.attempt(api, email="persona4@demo.co"), 429, "RATE_LIMITED")

    def test_sign_up_is_limited(self, api, business, clock, settings):
        settings.SIGN_UP_MAX_PER_IP = 2
        for number in range(2):
            body = {**NEW_ACCOUNT, "email": f"persona{number}@correo.co"}
            assert api.post("/v1/auth/sign-up", body).status_code == 201
        body = {**NEW_ACCOUNT, "email": "persona3@correo.co"}
        assert_error(api.post("/v1/auth/sign-up", body), 429, "RATE_LIMITED")

    def test_a_forged_address_does_not_avoid_the_limit(self, api, db, clock, settings):
        settings.SIGN_IN_MAX_PER_IP = 1
        body = {"email": "a@demo.co", "password": PASSWORD}
        for number in range(2):
            response = api.post("/v1/auth/sign-in", body, HTTP_X_FORWARDED_FOR=f"1.1.1.{number}")
        assert_error(response, 429, "RATE_LIMITED")

    def test_behind_a_trusted_proxy_the_last_address_counts(self, api, db, clock, settings):
        """The proxy adds the real one at the end; the rest can be made up."""
        settings.TRUST_PROXY_HEADERS = True
        settings.SIGN_IN_MAX_PER_IP = 1
        body = {"email": "a@demo.co", "password": PASSWORD}
        codes = [
            api.post("/v1/auth/sign-in", body, HTTP_X_FORWARDED_FOR=forwarded).status_code
            for forwarded in ["1.1.1.1, 9.9.9.9", "2.2.2.2, 9.9.9.9", "1.1.1.1, 8.8.8.8"]
        ]
        assert codes == [401, 429, 401]

    def test_no_email_is_stored_to_count(self, api, db):
        from apps.common.models import RateLimitCounter

        self.attempt(api)
        keys = " ".join(RateLimitCounter.objects.values_list("key", flat=True))
        assert keys
        assert "cliente@demo.co" not in keys
