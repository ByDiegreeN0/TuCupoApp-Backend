from rest_framework import serializers

from apps.common.fields import InstantField
from apps.dashboard.selectors import Grouping


class DashboardQuery(serializers.Serializer):
    grouping = serializers.ChoiceField([item.value for item in Grouping])

    def get_fields(self):
        # "from" is a reserved word in Python.
        return {
            "from": InstantField(source="since"),
            "to": InstantField(source="until"),
            **super().get_fields(),
        }


class TotalsSerializer(serializers.Serializer):
    booked = serializers.IntegerField()
    completed = serializers.IntegerField()
    pending = serializers.IntegerField()
    canceled = serializers.IntegerField()


class PointSerializer(serializers.Serializer):
    position = serializers.IntegerField()
    completed = serializers.IntegerField()
    pending = serializers.IntegerField()
    canceled = serializers.IntegerField()


class DashboardSerializer(serializers.Serializer):
    totals = TotalsSerializer()
    series = PointSerializer(many=True)
