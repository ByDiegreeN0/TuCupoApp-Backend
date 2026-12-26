from datetime import date

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from rest_framework import serializers

from apps.accounts.fields import EmailField, NameField, PhoneField
from apps.businesses.serializers import BusinessSerializer
from apps.common.dates import today
from apps.common.fields import DayField, InstantField, TextField
from apps.common.pagination import PageQuery
from apps.images.fields import ImageUrlField


class SignInBody(serializers.Serializer):
    email = EmailField()
    password = TextField(trim_whitespace=False)


class SignUpBody(serializers.Serializer):
    name = NameField()
    email = EmailField()
    phone = PhoneField()
    password = TextField(trim_whitespace=False, max_length=128)
    businessCode = TextField(source="business_code", max_length=60)

    def validate_password(self, value):
        try:
            validate_password(value)
        except ValidationError as error:
            raise serializers.ValidationError(error.messages) from error
        return value


class AccountBody(serializers.Serializer):
    """Every field is required: the account is replaced as a whole."""

    name = NameField()
    phone = PhoneField()
    photo = ImageUrlField()
    birthDate = DayField(source="birth_date", allow_null=True)

    def validate_birthDate(self, value):
        if value and not date(1900, 1, 1) <= value <= today():
            raise serializers.ValidationError("Debe estar entre 1900 y hoy.")
        return value


class ClientsQuery(PageQuery):
    search = TextField(required=False, allow_blank=True, max_length=200)


class SessionUserSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    name = serializers.CharField()
    email = serializers.EmailField()
    phone = serializers.CharField()
    photo = ImageUrlField()


class AccessSerializer(serializers.Serializer):
    """Who the account is, where and what it may do. Receives a User."""

    user = SessionUserSerializer(source="*")
    business = BusinessSerializer()
    roles = serializers.ListField(child=serializers.CharField(), source="role_codes")
    permissions = serializers.ListField(child=serializers.CharField(), source="permission_codes")


class SessionSerializer(AccessSerializer):
    """The same, plus the token of a session that was just opened."""

    token = serializers.SerializerMethodField()

    def get_token(self, user) -> str:
        return self.context["token"]


class AccountSerializer(SessionUserSerializer):
    """What people see of their own account. Never the internal notes."""

    birthDate = DayField(source="birth_date", allow_null=True)


class ClientSerializer(AccountSerializer):
    """What the business sees of a client."""

    notes = serializers.CharField()
    registeredAt = InstantField(source="registered_at")


class ClientDetailSerializer(ClientSerializer):
    totalVisits = serializers.IntegerField(source="total_visits")
    lastVisit = InstantField(source="last_visit", allow_null=True)
