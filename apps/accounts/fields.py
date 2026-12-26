"""Fields with the rules for people's data, shared by sign up and the account."""

from django.core.exceptions import ValidationError
from rest_framework import serializers

from apps.accounts.validators import clean_phone
from apps.common.fields import TextField


class NameField(TextField):
    def __init__(self, **kwargs):
        super().__init__(min_length=3, max_length=80, **kwargs)


class EmailField(TextField, serializers.EmailField):
    """Always in lower case and without spaces around it."""

    def __init__(self, **kwargs):
        super().__init__(max_length=254, **kwargs)

    def to_internal_value(self, data):
        return super().to_internal_value(data).lower()


class PhoneField(TextField):
    def to_internal_value(self, data):
        try:
            return clean_phone(super().to_internal_value(data))
        except ValidationError as error:
            raise serializers.ValidationError(error.messages) from error
