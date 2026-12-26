from typing import ClassVar

from django.db import Error, connection
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from rest_framework.serializers import Serializer
from rest_framework.views import APIView

from apps.common.errors import ApiError, ErrorCode


class ApiView(APIView):
    """
    Base of every endpoint. Each one declares what it requires:

        access = {"GET": ("services.read",), "POST": ("services.write",)}

    One of the listed permissions is enough, and an empty tuple asks only for a
    session. A method that is not declared does not exist.
    """

    access: ClassVar[dict[str, tuple[str, ...]]] = {}

    def read_body(self, serializer: type[Serializer], **options) -> dict:
        return self._validate(serializer(data=self.request.data, **options))

    def read_query(self, serializer: type[Serializer], **options) -> dict:
        """A parameter without a value counts as absent."""
        given = {key: value for key, value in self.request.query_params.items() if value}
        return self._validate(serializer(data=given, **options))

    @staticmethod
    def _validate(serializer: Serializer) -> dict:
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data

    def finalize_response(self, *args, **kwargs):
        response = super().finalize_response(*args, **kwargs)
        # Personal data: neither the phone nor a proxy should keep a copy.
        response["Cache-Control"] = "no-store"
        return response


class PublicView(ApiView):
    """Without a session: an old token in the header is ignored."""

    authentication_classes = ()
    permission_classes = ()
    # Without it, OPTIONS would describe the view instead of not existing.
    metadata_class = None


def _answer(error: ApiError, status: int | None = None) -> JsonResponse:
    return JsonResponse(error.body, status=status or error.status)


@csrf_exempt
def not_found(request, exception=None):
    return _answer(ApiError(ErrorCode.NOT_FOUND))


@csrf_exempt
def bad_request(request, exception=None):
    message = "Petición no válida. Revisa que la dirección esté en ALLOWED_HOSTS."
    return _answer(ApiError(ErrorCode.VALIDATION, message))


@csrf_exempt
def server_error(request):
    return _answer(ApiError(ErrorCode.UNKNOWN))


@csrf_exempt
def health(request):
    """Public: tells whether the server and its database are working."""
    if request.method not in {"GET", "HEAD"}:
        return not_found(request)
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except Error:
        error = ApiError(ErrorCode.UNKNOWN, "La base de datos no responde.")
        return _answer(error, status=503)
    return JsonResponse({"status": "ok"})
