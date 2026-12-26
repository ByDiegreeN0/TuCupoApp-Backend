from django.core.validators import URLValidator

from apps.images.references import is_own

is_web_address = URLValidator(schemes=["http", "https"])


def validate_reference(reference: str) -> None:
    """An image stored here or an http(s) address."""
    if not is_own(reference):
        is_web_address(reference)
