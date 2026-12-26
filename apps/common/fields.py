"""Serializer fields with the formats of the contract. They do not guess types."""

import unicodedata

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.common.dates import format_instant, parse_day, parse_instant


class TextField(serializers.CharField):
    """Only text: a number is a mistake, not something to convert."""

    def to_internal_value(self, data):
        if not isinstance(data, str):
            self.fail("invalid")
        return super().to_internal_value(unicodedata.normalize("NFC", data))


class OptionalTextOutput(serializers.CharField):
    """Stored as empty text, answered as null."""

    def __init__(self, **kwargs):
        super().__init__(read_only=True, allow_null=True, **kwargs)

    def to_representation(self, value):
        return value or None


class WholeNumberField(serializers.IntegerField):
    def to_internal_value(self, data):
        if not isinstance(data, int) or isinstance(data, bool):
            self.fail("invalid")
        return super().to_internal_value(data)


class TrueOrFalseField(serializers.BooleanField):
    def to_internal_value(self, data):
        if not isinstance(data, bool):
            self.fail("invalid", input=data)
        return data


@extend_schema_field(OpenApiTypes.DATETIME)
class InstantField(serializers.Field):
    default_error_messages = {
        "invalid": "Debe ser un instante ISO 8601 con zona, como 2026-12-28T21:00:00.000Z."
    }

    def to_internal_value(self, data):
        try:
            return parse_instant(data)
        except TypeError, ValueError:
            self.fail("invalid")

    def to_representation(self, value):
        return format_instant(value)


@extend_schema_field(OpenApiTypes.DATE)
class DayField(serializers.Field):
    default_error_messages = {"invalid": "Debe ser un día con el formato AAAA-MM-DD."}

    def to_internal_value(self, data):
        try:
            return parse_day(data)
        except TypeError, ValueError:
            self.fail("invalid")

    def to_representation(self, value):
        return value.isoformat()
