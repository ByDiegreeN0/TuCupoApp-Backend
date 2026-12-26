"""
How image addresses are stored.

An image uploaded here is stored by its name ("images/ab12….jpg") and its full
address is built when answering. That way the images keep working when the
address of the server changes, or when they move to S3.
"""

import re

from django.conf import settings
from django.core.files.storage import default_storage

FOLDER = "images"
FILE_NAME = r"[0-9a-f]{32}\.(?:jpg|png|webp)"
OWN_REFERENCE = re.compile(rf"{FOLDER}/{FILE_NAME}")
OWN_ADDRESS = re.compile(rf"https?://[^?#]+/({FOLDER}/{FILE_NAME})(?:\?.*)?")


def is_own(reference: str) -> bool:
    return OWN_REFERENCE.fullmatch(reference) is not None


def to_url(reference: str) -> str | None:
    """The absolute address of a stored image, or None without an image."""
    if not reference:
        return None
    if not is_own(reference):
        return reference
    url = default_storage.url(reference)
    return url if "://" in url else f"{settings.PUBLIC_BASE_URL}{url}"


def to_reference(url: str) -> str:
    """What is stored for an address: only the name when the image is ours."""
    match = OWN_ADDRESS.fullmatch(url)
    if match and default_storage.exists(match[1]):
        return match[1]
    return url
