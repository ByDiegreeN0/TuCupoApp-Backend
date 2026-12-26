import re
from uuid import UUID

from apps.common.errors import ApiError, ErrorCode

UUID_FORMAT = re.compile(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}", re.IGNORECASE)


def parse_id(text: str) -> UUID:
    """An id with another format cannot belong to anything: NOT_FOUND, never a 500."""
    if not UUID_FORMAT.fullmatch(text):
        raise ApiError(ErrorCode.NOT_FOUND)
    return UUID(text)
