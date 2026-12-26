"""Only for browsers, such as Expo web. The phone app does not use CORS."""

import pytest

ORIGIN = "http://localhost:8081"


@pytest.fixture(autouse=True)
def _allowed(settings):
    settings.CORS_ALLOWED_ORIGINS = [ORIGIN]


def preflight(api, origin):
    return api.options(
        "/v1/appointments",
        HTTP_ORIGIN=origin,
        HTTP_ACCESS_CONTROL_REQUEST_METHOD="PATCH",
        HTTP_ACCESS_CONTROL_REQUEST_HEADERS="authorization,content-type",
    )


def test_an_allowed_origin_can_ask_before_sending_the_token(api):
    response = preflight(api, ORIGIN)
    assert response.status_code == 200
    assert response["Access-Control-Allow-Origin"] == ORIGIN
    assert "PATCH" in response["Access-Control-Allow-Methods"]
    assert "authorization" in response["Access-Control-Allow-Headers"]


def test_errors_can_be_read_by_the_allowed_origin(api, db):
    response = api.get("/v1/account", HTTP_ORIGIN=ORIGIN)
    assert response.status_code == 401
    assert response["Access-Control-Allow-Origin"] == ORIGIN


def test_another_origin_receives_no_permission(api):
    assert "Access-Control-Allow-Origin" not in preflight(api, "https://evil.example.com")
