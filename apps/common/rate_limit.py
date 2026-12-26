"""
Limits attempts by fixed windows of time.

The count lives in PostgreSQL and grows in a single atomic statement, so it is
exact even when several Gunicorn processes receive attempts at the same time.
"""

import hashlib
import math
from datetime import UTC, datetime

from django.conf import settings
from django.db import connection
from django.utils import timezone

from apps.common.errors import ApiError, ErrorCode
from apps.common.models import RateLimitCounter

COUNT_ATTEMPT = """
    INSERT INTO common_ratelimitcounter AS counter (key, window_start, count)
    VALUES (%s, %s, 1)
    ON CONFLICT (key) DO UPDATE SET
        count = CASE WHEN counter.window_start = EXCLUDED.window_start
                     THEN counter.count + 1 ELSE 1 END,
        window_start = EXCLUDED.window_start
    RETURNING count
"""


def client_address(request) -> str:
    """The address of the caller. Forwarded ones count only behind our own proxy."""
    if settings.TRUST_PROXY_HEADERS:
        forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[-1].strip()
        if forwarded:
            return forwarded
    return request.META.get("REMOTE_ADDR", "")


def _key(scope: str, origin: str) -> str:
    return hashlib.sha256(f"{scope}|{origin}".encode()).hexdigest()


def count_attempt(scope: str, origin: str, limit: int) -> None:
    """Counts an attempt and raises RATE_LIMITED when there have been too many."""
    seconds = settings.RATE_LIMIT_WINDOW.total_seconds()
    now = timezone.now()
    window_start = datetime.fromtimestamp(now.timestamp() // seconds * seconds, tz=UTC)
    with connection.cursor() as cursor:
        cursor.execute(COUNT_ATTEMPT, [_key(scope, origin), window_start])
        (count,) = cursor.fetchone()
    if count == 1:
        RateLimitCounter.objects.filter(window_start__lt=window_start).delete()
    if count > limit:
        remaining = (window_start + settings.RATE_LIMIT_WINDOW - now).total_seconds()
        retry_after = str(max(1, math.ceil(remaining)))
        raise ApiError(ErrorCode.RATE_LIMITED, headers={"Retry-After": retry_after})


def forget_attempts(scope: str, origin: str) -> None:
    RateLimitCounter.objects.filter(key=_key(scope, origin)).delete()
