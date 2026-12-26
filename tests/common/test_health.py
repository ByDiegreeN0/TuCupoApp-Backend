import pytest
from django.db import OperationalError, connection

from tests.helpers import assert_error


@pytest.mark.django_db
def test_health_is_public_and_checks_the_database(api):
    response = api.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.django_db
def test_health_fails_when_the_database_does_not_answer(api, monkeypatch):
    def fail(*args, **kwargs):
        raise OperationalError("could not connect to 10.0.0.1")

    monkeypatch.setattr(connection, "cursor", fail)
    response = api.get("/health")
    assert_error(response, 503, "UNKNOWN")
    assert "10.0.0.1" not in response.content.decode()
