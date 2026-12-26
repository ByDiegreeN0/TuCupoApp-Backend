"""Turns any exception raised by a view into an answer with the shape of the contract."""

import logging
from urllib.parse import quote

from django.core.exceptions import PermissionDenied, SuspiciousOperation
from django.http import Http404
from rest_framework import exceptions
from rest_framework.response import Response
from rest_framework.views import set_rollback

from apps.common.errors import ApiError, ErrorCode

logger = logging.getLogger(__name__)


def describe(detail) -> str:
    """Flattens the errors of a serializer: "phone: Debe tener 10 dígitos."."""
    if isinstance(detail, dict):
        parts = []
        for field, value in detail.items():
            text = describe(value)
            parts.append(text if field == "non_field_errors" else f"{field}: {text}")
        return " ".join(parts)
    if isinstance(detail, list):
        return " ".join(describe(item) for item in detail)
    return str(detail)


def to_api_error(exc: Exception) -> ApiError:
    match exc:
        case ApiError():
            return exc
        case exceptions.NotAuthenticated() | exceptions.AuthenticationFailed():
            header = getattr(exc, "auth_header", None) or "Bearer"
            return ApiError(ErrorCode.UNAUTHENTICATED, headers={"WWW-Authenticate": header})
        case exceptions.PermissionDenied() | PermissionDenied():
            return ApiError(ErrorCode.FORBIDDEN)
        # A method outside the contract is a route that does not exist.
        case Http404() | exceptions.NotFound() | exceptions.MethodNotAllowed():
            return ApiError(ErrorCode.NOT_FOUND)
        case exceptions.APIException() if exc.status_code < 500:
            return ApiError(ErrorCode.VALIDATION, describe(exc.detail))
        # Django's limits: too many fields, too many files or too much text.
        case SuspiciousOperation():
            return ApiError(ErrorCode.VALIDATION, "La petición no es válida.")
        case _:
            return ApiError(ErrorCode.UNKNOWN)


def exception_handler(exc: Exception, context: dict) -> Response:
    error = to_api_error(exc)
    if error.code is ErrorCode.UNKNOWN:
        # Encoded, so a line break in it cannot pass for another entry of the log.
        path = quote(context["request"].path)
        logger.error("Unexpected error in %s", path, exc_info=exc)
    set_rollback()
    return Response(error.body, status=error.status, headers=error.headers)
