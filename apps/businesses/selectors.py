import re

from apps.businesses.models import CODE_FORMAT, Business, normalize_code
from apps.common.errors import ApiError, ErrorCode


def find_business(code: str) -> Business:
    """By the code that people type, or NOT_FOUND."""
    code = normalize_code(code)
    business = None
    if re.fullmatch(CODE_FORMAT, code):
        business = Business.objects.filter(code=code).first()
    if business is None:
        raise ApiError(ErrorCode.NOT_FOUND)
    return business
