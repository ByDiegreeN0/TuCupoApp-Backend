import importlib

import pytest
from django.core.management import call_command

import config.urls


def test_the_schema_is_complete(tmp_path):
    """Fails if a view does not describe what it receives and answers."""
    call_command("spectacular", "--validate", "--fail-on-warn", "--file", tmp_path / "schema.yaml")
    text = (tmp_path / "schema.yaml").read_text(encoding="utf8")
    for path in ("/v1/auth/sign-in", "/v1/appointments/{id}/cancel", "/v1/images"):
        assert path in text


def test_available_in_development(client):
    page = client.get("/v1/docs")
    assert page.status_code == 200
    assert b"swagger" in page.content
    assert client.get("/v1/schema").status_code == 200


@pytest.fixture
def production_urls(settings):
    settings.IS_PRODUCTION = True
    yield importlib.reload(config.urls)
    settings.IS_PRODUCTION = False
    importlib.reload(config.urls)


def test_does_not_exist_in_production(production_urls):
    routes = [str(pattern.pattern) for pattern in production_urls.urlpatterns]
    assert "v1/docs" not in routes
    assert "v1/schema" not in routes
