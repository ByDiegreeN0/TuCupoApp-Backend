"""The server refuses to start with an unsafe configuration."""

import os
import subprocess
import sys

import pytest

SAFE = {
    "APP_ENV": "production",
    "SECRET_KEY": "x" * 60,
    "POSTGRES_PASSWORD": "own-password",
    "PUBLIC_BASE_URL": "https://api.ejemplo.com",
    "ALLOWED_HOSTS": "api.ejemplo.com",
}


def load(code: str = "", **changes) -> subprocess.CompletedProcess:
    values = {**SAFE, **changes}
    environment = {key: value for key, value in values.items() if value is not None}
    return subprocess.run(  # noqa: S603
        [sys.executable, "-c", f"from config import settings\n{code}"],
        env={"PATH": os.environ["PATH"], **environment},
        capture_output=True,
        text=True,
        check=False,
    )


def test_production_starts_with_everything_set():
    result = load(
        "assert not settings.DEBUG\n"
        "assert settings.SECURE_SSL_REDIRECT and settings.SECURE_HSTS_SECONDS\n"
        "assert settings.SESSION_COOKIE_SECURE and settings.CSRF_COOKIE_SECURE"
    )
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    ("changes", "mentioned"),
    [
        ({"SECRET_KEY": None}, "SECRET_KEY"),
        ({"SECRET_KEY": ""}, "SECRET_KEY"),
        # Without APP_ENV it is production: forgetting it is never unsafe.
        ({"APP_ENV": None, "SECRET_KEY": None}, "SECRET_KEY"),
        ({"DEBUG": "true"}, "DEBUG"),
        ({"POSTGRES_PASSWORD": None}, "POSTGRES_PASSWORD"),
        ({"POSTGRES_PASSWORD": "local-only"}, "POSTGRES_PASSWORD"),
        ({"PUBLIC_BASE_URL": "http://api.ejemplo.com"}, "PUBLIC_BASE_URL"),
        ({"ALLOWED_HOSTS": None}, "ALLOWED_HOSTS"),
        ({"ALLOWED_HOSTS": " , "}, "ALLOWED_HOSTS"),
        ({"APP_ENV": "staging"}, "APP_ENV"),
        ({"SESSION_TOKEN_DAYS": "many"}, "SESSION_TOKEN_DAYS"),
    ],
)
def test_production_does_not_start(changes, mentioned):
    result = load(**changes)
    assert result.returncode != 0
    assert "ImproperlyConfigured" in result.stderr
    assert mentioned in result.stderr


def test_development_starts_without_configuration():
    result = load(
        "assert not settings.DEBUG\n"
        # The computer itself and the Android emulator.
        "assert {'localhost', '127.0.0.1', '10.0.2.2'} <= set(settings.ALLOWED_HOSTS)",
        **{**dict.fromkeys(SAFE), "APP_ENV": "development"},
    )
    assert result.returncode == 0, result.stderr
