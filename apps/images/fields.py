from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.common.fields import TextField
from apps.images.references import is_own, to_reference, to_url

is_web_address = URLValidator(schemes=["http", "https"])


@extend_schema_field(OpenApiTypes.URI)
class ImageUrlField(TextField):
    """An http(s) address or null outside; a stored reference or "" inside."""

    def __init__(self, **kwargs):
        super().__init__(max_length=500, allow_null=True, **kwargs)

    def run_validation(self, data=serializers.empty):
        return super().run_validation(data) or ""

    def to_internal_value(self, data):
        reference = to_reference(super().to_internal_value(data))
        if not is_own(reference):
            try:
                is_web_address(reference)
            except ValidationError as error:
                raise serializers.ValidationError(error.messages) from error
        return reference

    def to_representation(self, value):
        return to_url(value)
