"""Receives an image from outside and stores a clean copy of it."""

import secrets
from io import BytesIO
from typing import BinaryIO

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from PIL import Image, ImageOps

from apps.common.errors import ApiError, ErrorCode
from apps.images.references import FOLDER

# MPO is what many phones produce: a JPEG with more than one picture inside.
STORED_AS = {"JPEG": "JPEG", "MPO": "JPEG", "PNG": "PNG", "WEBP": "WEBP"}
EXTENSIONS = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}
QUALITY = 85


def _rejected(reason: str) -> ApiError:
    return ApiError(ErrorCode.VALIDATION, f"file: {reason}")


def _clean_copy(file: BinaryIO) -> tuple[bytes, str]:
    """
    Decodes the image and draws it again: only the pixels survive. Neither the
    metadata (location, phone) nor anything hidden in the file is kept.
    """
    side = settings.STORED_IMAGE_SIDE
    with Image.open(file, formats=("JPEG", "PNG", "WEBP")) as original:
        # Known from the header, before using memory for the pixels.
        if original.width * original.height > settings.MAX_IMAGE_PIXELS:
            raise _rejected("La imagen tiene demasiados píxeles.")
        format = STORED_AS[original.format]
        original.draft("RGB", (side, side))
        keeps_alpha = format != "JPEG" and original.has_transparency_data
        image = original.convert("RGBA" if keeps_alpha else "RGB")
    image.thumbnail((side, side))
    image = ImageOps.exif_transpose(image)
    image.info = {}
    output = BytesIO()
    options = {} if format == "PNG" else {"quality": QUALITY}
    image.save(output, format, **options)
    return output.getvalue(), EXTENSIONS[format]


def store_image(file: BinaryIO, *, size: int, name: str = "") -> str:
    """Returns the reference to store. The name is random unless one is given."""
    if size > settings.MAX_IMAGE_BYTES:
        raise _rejected("La imagen pesa demasiado.")
    try:
        content, extension = _clean_copy(file)
    except ApiError:
        raise
    # A damaged or hostile file can fail in many ways inside the decoder.
    except Exception as error:
        raise _rejected("No es una imagen JPEG, PNG o WebP válida.") from error
    path = f"{FOLDER}/{name or secrets.token_hex(16)}.{extension}"
    return default_storage.save(path, ContentFile(content))
