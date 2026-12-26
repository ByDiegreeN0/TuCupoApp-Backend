"""Every failure has the error shape of the contract, wherever it comes from."""

import json

import pytest
from django.test import Client

from tests.helpers import assert_error


@pytest.mark.parametrize("path", ["/", "/v1", "/v1/", "/v1/unknown", "/other", "/v1/services/"])
def test_unknown_routes_answer_not_found_without_redirecting(client_api, path):
    assert_error(client_api.get(path), 404, "NOT_FOUND")


def test_unknown_routes_answer_json_in_debug_mode_too(api, settings):
    settings.DEBUG = True
    assert_error(api.get("/v1/unknown"), 404, "NOT_FOUND")


def test_a_method_outside_the_contract_does_not_exist(client_api, api):
    assert_error(client_api.delete("/v1/faq"), 404, "NOT_FOUND")
    assert_error(api.get("/v1/auth/sign-in"), 404, "NOT_FOUND")


@pytest.mark.parametrize("body", ["{", "[1", "not json", '"text"', "[]", "null"])
def test_a_malformed_body_is_a_validation_error(api, db, body):
    response = api.generic("POST", "/v1/auth/sign-in", body, content_type="application/json")
    assert_error(response, 422, "VALIDATION")


def test_a_body_nested_without_end_is_a_validation_error(api, db):
    body = "[" * 100_000
    response = api.generic("POST", "/v1/auth/sign-in", body, content_type="application/json")
    assert_error(response, 422, "VALIDATION")


def test_a_recursion_of_our_own_is_not_blamed_on_the_client(client_api, monkeypatch):
    def fail(*args, **kwargs):
        raise RecursionError

    monkeypatch.setattr("apps.faq.views.list_faq", fail)
    assert_error(client_api.get("/v1/faq"), 500, "UNKNOWN")


def test_another_content_type_is_a_validation_error(api, db):
    response = api.generic("POST", "/v1/auth/sign-in", "a=1", content_type="text/plain")
    assert_error(response, 422, "VALIDATION")


def test_the_accept_header_does_not_change_the_answer(client_api):
    response = client_api.get("/v1/faq", HTTP_ACCEPT="text/html")
    assert response.status_code == 200
    assert response["Content-Type"] == "application/json"


def test_an_unexpected_error_hides_the_details(client_user, sign_in, monkeypatch, caplog):
    def fail(*args, **kwargs):
        raise RuntimeError("secret detail")

    monkeypatch.setattr("apps.faq.views.list_faq", fail)
    response = sign_in(client_user).get("/v1/faq")
    assert_error(response, 500, "UNKNOWN")
    assert "secret detail" not in response.content.decode()
    # The cause is for whoever runs the server.
    assert "secret detail" in caplog.text


def test_an_unexpected_error_takes_one_line_whatever_the_path(api, monkeypatch, caplog):
    def fail(*args, **kwargs):
        raise RuntimeError

    monkeypatch.setattr("apps.businesses.views.find_business", fail)
    assert_error(api.get("/v1/businesses/A%0AFORGED%1B"), 500, "UNKNOWN")
    messages = [record.getMessage() for record in caplog.records]
    assert "Unexpected error in /v1/businesses/A%0AFORGED%1B" in messages
    assert all(message.isprintable() for message in messages)


def test_a_failure_outside_the_views_has_the_same_shape(settings):
    settings.MIDDLEWARE = ["tests.common.broken_middleware.broken"]
    response = Client(raise_request_exception=False).get("/v1/faq")
    assert_error(response, 500, "UNKNOWN")


def test_a_host_outside_the_allowed_ones_is_explained(api):
    response = api.get("/v1/faq", HTTP_HOST="evil.example.com")
    assert_error(response, 422, "VALIDATION")


def test_a_body_that_is_too_big_is_rejected(api, db, settings):
    settings.MAX_JSON_BYTES = 100
    body = json.dumps({"email": "a@correo.co", "password": "x" * 200})
    response = api.generic("POST", "/v1/auth/sign-in", body, content_type="application/json")
    assert_error(response, 422, "VALIDATION")


def test_api_answers_are_never_cached(client_api):
    assert client_api.get("/v1/faq")["Cache-Control"] == "no-store"
