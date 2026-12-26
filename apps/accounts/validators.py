import re

from django.core.exceptions import ValidationError

PHONE = re.compile(r"[0-9]{10}")


def clean_phone(value: str) -> str:
    """Ten digits. The spaces people type are removed."""
    phone = re.sub(r"\s", "", value)
    if not PHONE.fullmatch(phone):
        raise ValidationError("Debe tener 10 dígitos.")
    return phone


class LettersAndNumbersValidator:
    """Same rule the app shows when creating an account."""

    message = "La contraseña debe tener letras y números."

    def validate(self, password, user=None):
        if not re.search(r"[a-z]", password, re.IGNORECASE) or not re.search(r"[0-9]", password):
            raise ValidationError(self.message)

    def get_help_text(self):
        return self.message
