"""Every route against every kind of session."""

import pytest

from tests.helpers import MISSING_ID, assert_error

ADMIN, CLIENT = "ADMIN", "CLIENT"
BOTH = {ADMIN, CLIENT}

ROUTES = [
    ("GET", "/auth/permissions", BOTH),
    ("GET", "/services", BOTH),
    ("GET", f"/services/{MISSING_ID}", BOTH),
    ("POST", "/services", {ADMIN}),
    ("PUT", f"/services/{MISSING_ID}", {ADMIN}),
    ("DELETE", f"/services/{MISSING_ID}", {ADMIN}),
    ("GET", "/appointments", BOTH),
    ("GET", f"/appointments/{MISSING_ID}", BOTH),
    ("POST", "/appointments", {CLIENT}),
    ("PATCH", f"/appointments/{MISSING_ID}", {ADMIN}),
    ("POST", f"/appointments/{MISSING_ID}/complete", {ADMIN}),
    ("POST", f"/appointments/{MISSING_ID}/cancel", BOTH),
    ("GET", "/business-hours", BOTH),
    ("GET", "/availability", BOTH),
    ("GET", "/clients", {ADMIN}),
    ("GET", f"/clients/{MISSING_ID}", {ADMIN}),
    ("GET", "/dashboard", {ADMIN}),
    ("GET", "/account", BOTH),
    ("PUT", "/account", BOTH),
    ("GET", "/faq", {CLIENT}),
    ("POST", "/images", BOTH),
    ("POST", "/auth/sign-out", BOTH),
]
IDS = [f"{method} {path.replace(MISSING_ID, ':id')}" for method, path, _ in ROUTES]


@pytest.mark.parametrize(("method", "path", "allowed"), ROUTES, ids=IDS)
class TestMatrix:
    def test_without_a_session(self, api, db, method, path, allowed):
        assert_error(api.generic(method, f"/v1{path}"), 401, "UNAUTHENTICATED")

    @pytest.mark.parametrize("role", [ADMIN, CLIENT])
    def test_with_a_role(self, make_user, sign_in, method, path, allowed, role):
        response = sign_in(make_user(role)).generic(method, f"/v1{path}")
        if role in allowed:
            assert response.status_code in {200, 204, 404, 422}, response.content
        else:
            assert_error(response, 403, "FORBIDDEN")

    def test_without_any_role(self, make_user, sign_in, method, path, allowed):
        response = sign_in(make_user()).generic(method, f"/v1{path}")
        if path in {"/auth/permissions", "/auth/sign-out", "/business-hours"}:
            assert response.status_code in {200, 204}
        else:
            assert_error(response, 403, "FORBIDDEN")


def test_no_route_of_the_api_is_missing_here():
    """A new route must be added to the matrix."""
    from apps.accounts.views import SignInView, SignUpView
    from apps.businesses.views import BusinessView
    from config.urls import api_urlpatterns

    declared = set()
    for pattern in api_urlpatterns:
        view = pattern.callback.view_class
        if view in {SignInView, SignUpView, BusinessView}:
            continue
        path = "/" + str(pattern.pattern).replace("<str:id>", MISSING_ID)
        declared |= {(method, path) for method in view.access}
    assert declared == {(method, path) for method, path, _ in ROUTES}


def test_write_does_not_include_read(make_user, sign_in):
    """Permissions are not inherited: each one is granted on its own."""
    from apps.accounts.models import Permission, Role

    role = Role.objects.create(code="EDITOR", name="Editor")
    role.permissions.set(Permission.objects.filter(code="services.write"))
    api = sign_in(make_user("EDITOR"))
    assert_error(api.get("/v1/services"), 403, "FORBIDDEN")
    assert_error(api.post("/v1/services", {}), 422, "VALIDATION")
    body = api.get("/v1/auth/permissions").json()
    assert (body["roles"], body["permissions"]) == (["EDITOR"], ["services.write"])


def test_a_view_that_does_not_declare_permissions_is_closed(admin):
    from rest_framework.test import APIRequestFactory, force_authenticate

    from apps.common.views import ApiView

    class ForgottenView(ApiView):
        def get(self, request):
            raise AssertionError("must not run")

    request = APIRequestFactory().get("/")
    force_authenticate(request, admin)
    assert ForgottenView.as_view()(request).status_code == 404
