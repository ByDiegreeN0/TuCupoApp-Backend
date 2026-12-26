from rest_framework import serializers

from apps.businesses.models import Mode
from apps.images.fields import ImageUrlField


class ThemeSerializer(serializers.Serializer):
    mode = serializers.ChoiceField(Mode.choices)
    primary = serializers.CharField()
    onPrimary = serializers.CharField(source="on_primary")


class BusinessSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    code = serializers.CharField()
    name = serializers.CharField()
    tagline = serializers.CharField()
    logo = ImageUrlField()
    theme = ThemeSerializer(source="*")
