"""Assertions and shortcuts shared by the tests."""

from datetime import datetime
from zoneinfo import ZoneInfo

BOGOTA = ZoneInfo("America/Bogota")
MISSING_ID = "00000000-0000-4000-8000-000000000000"


def assert_error(response, status: int, code: str) -> None:
    """The exact error shape of the contract, with nothing else around it."""
    body = response.json()
    assert (response.status_code, body.get("error", {}).get("code")) == (status, code), body
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "message"}
    assert isinstance(body["error"]["message"], str)
    assert body["error"]["message"]


def bogota(day: str, time: str) -> datetime:
    return datetime.fromisoformat(f"{day}T{time}").replace(tzinfo=BOGOTA)


def iso(instant: datetime) -> str:
    """The instant as the app sends it."""
    utc = instant.astimezone(ZoneInfo("UTC"))
    return f"{utc:%Y-%m-%dT%H:%M:%S}.{utc.microsecond // 1000:03d}Z"
