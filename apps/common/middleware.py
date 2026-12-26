"""Limits the size of what is received, and leaves nothing of it unread."""

from django.conf import settings
from django.http import JsonResponse

from apps.common.errors import ApiError, ErrorCode

CHUNK = 64 * 1024
# Separators and headers around the file in a multipart body.
MULTIPART_MARGIN = 64 * 1024


def largest_body() -> int:
    return settings.MAX_IMAGE_BYTES + MULTIPART_MARGIN


class UnreadBodyMiddleware:
    """
    Reads what is left of a body the answer did not need: a rejected photo, for example.

    Gunicorn closes a connection with data still arriving, which would cut this answer or
    the next one: the phone would see a network failure instead of the reason. It goes
    first, to cover the answers of every other middleware.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        self.discard(request, up_to=4 * largest_body())
        return response

    @staticmethod
    def discard(request, up_to: int) -> None:
        received = 0
        try:
            while received < up_to and (chunk := request.read(CHUNK)):
                received += len(chunk)
        except OSError:
            pass  # The client is gone, and nobody is waiting for the answer.


class RequestSizeLimitMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        limit = settings.MAX_JSON_BYTES
        if request.content_type == "multipart/form-data":
            limit = largest_body()
        if self.size_of(request) <= limit:
            return self.get_response(request)
        error = ApiError(ErrorCode.VALIDATION, "La petición pesa demasiado.")
        return JsonResponse(error.body, status=error.status)

    @staticmethod
    def size_of(request) -> int:
        length = request.META.get("CONTENT_LENGTH") or "0"
        return int(length) if length.isdigit() else 0
