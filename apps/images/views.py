from django.core.files.storage import default_storage
from django.http import FileResponse
from django.views.decorators.csrf import csrf_exempt
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response

from apps.common.views import ApiView, not_found
from apps.images.references import FOLDER, to_url
from apps.images.services import store_image

CONTENT_TYPES = {"jpg": "image/jpeg", "png": "image/png", "webp": "image/webp"}


class ImageBody(serializers.Serializer):
    file = serializers.FileField()


class ImageSerializer(serializers.Serializer):
    url = serializers.URLField()


class ImagesView(ApiView):
    access = {"POST": ("services.write", "account.write")}
    parser_classes = (MultiPartParser,)

    @extend_schema(request=ImageBody, responses={201: ImageSerializer})
    def post(self, request):
        file = self.read_body(ImageBody)["file"]
        url = to_url(store_image(file, size=file.size))
        return Response({"url": url}, status=status.HTTP_201_CREATED)


@csrf_exempt
def serve_image(request, file_name: str):
    """
    Public, like any image address: the phone asks for it without a token, and
    the name is random, so it cannot be guessed. The route only accepts names
    created here, and the content was drawn again when it was uploaded.
    """
    path = f"{FOLDER}/{file_name}"
    if request.method not in {"GET", "HEAD"} or not default_storage.exists(path):
        return not_found(request)
    content_type = CONTENT_TYPES[file_name.rsplit(".", 1)[1]]
    response = FileResponse(default_storage.open(path), content_type=content_type)
    # Each upload has a new name: a stored copy never gets old.
    response["Cache-Control"] = "public, max-age=31536000, immutable"
    response["Content-Security-Policy"] = "default-src 'none'"
    return response
