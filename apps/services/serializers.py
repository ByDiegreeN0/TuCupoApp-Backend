from rest_framework import serializers

from apps.common.fields import TextField, TrueOrFalseField, WholeNumberField
from apps.images.fields import ImageUrlField
from apps.services.services import RemovalResult

MINUTES_IN_A_DAY = 24 * 60
MAX_PRICE = 2_147_483_647  # What fits in the column.


class ServiceBody(serializers.Serializer):
    """Every field is required, both to create and to replace."""

    name = TextField(min_length=2, max_length=60)
    description = TextField(max_length=200, allow_blank=True)
    image = ImageUrlField()
    duration = WholeNumberField(min_value=1, max_value=MINUTES_IN_A_DAY)
    price = WholeNumberField(min_value=1, max_value=MAX_PRICE)
    active = TrueOrFalseField()


class ServiceSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    name = serializers.CharField()
    description = serializers.CharField()
    image = ImageUrlField()
    duration = serializers.IntegerField()
    price = serializers.IntegerField()
    active = serializers.BooleanField()


class RemovalSerializer(serializers.Serializer):
    result = serializers.ChoiceField(choices=[item.value for item in RemovalResult])
