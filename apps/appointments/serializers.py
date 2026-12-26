from rest_framework import serializers

from apps.appointments.models import Action, Status
from apps.common.fields import DayField, InstantField, OptionalTextOutput, TextField
from apps.common.pagination import PageQuery
from apps.images.fields import ImageUrlField

# Same limits as the forms of the app.
MAX_DESCRIPTION = 300
MAX_REASON = 200


# ------------------------------------------------------------------- Received
class AppointmentBody(serializers.Serializer):
    """To book, every field is required. To edit, only those that change arrive."""

    serviceId = TextField(source="service_id")
    start = InstantField()
    description = TextField(allow_blank=True, max_length=MAX_DESCRIPTION)


class CancelBody(serializers.Serializer):
    reason = TextField(allow_blank=True, allow_null=True, default="", max_length=MAX_REASON)

    def validate_reason(self, value):
        return value or ""


class AppointmentsQuery(PageQuery):
    clientId = TextField(source="client_id", required=False)
    status = serializers.ChoiceField(Status.values, required=False)
    view = serializers.ChoiceField(["UPCOMING", "HISTORY"], required=False)
    order = serializers.ChoiceField(["asc", "desc"], required=False)

    def get_fields(self):
        # "from" is a reserved word in Python.
        return {
            **super().get_fields(),
            "from": InstantField(source="since", required=False),
            "to": InstantField(source="until", required=False),
        }


class AvailabilityQuery(serializers.Serializer):
    day = DayField()
    serviceId = TextField(source="service_id")
    excludeAppointmentId = TextField(source="exclude_appointment_id", required=False)


# ------------------------------------------------------------------- Answered
class ChangeSerializer(serializers.Serializer):
    date = InstantField()
    action = serializers.ChoiceField(Action.values)
    author = serializers.CharField()
    detail = OptionalTextOutput()


class ClientSummarySerializer(serializers.Serializer):
    id = serializers.UUIDField()
    name = serializers.CharField()
    phone = serializers.CharField()
    photo = ImageUrlField()


class ServiceSummarySerializer(serializers.Serializer):
    id = serializers.UUIDField()
    name = serializers.CharField()
    image = ImageUrlField()


class AppointmentSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    clientId = serializers.UUIDField(source="client_id")
    serviceId = serializers.UUIDField(source="service_id")
    start = InstantField()
    duration = serializers.IntegerField()
    price = serializers.IntegerField()
    status = serializers.ChoiceField(Status.values)
    description = serializers.CharField()
    cancellationReason = OptionalTextOutput(source="cancellation_reason")
    createdAt = InstantField(source="created_at")
    updatedAt = InstantField(source="updated_at")
    history = ChangeSerializer(many=True)
    client = ClientSummarySerializer()
    service = ServiceSummarySerializer()


class BusinessHoursSerializer(serializers.Serializer):
    days = serializers.ListField(child=serializers.IntegerField())
    opensAt = serializers.TimeField(source="opens_at", format="%H:%M")
    closesAt = serializers.TimeField(source="closes_at", format="%H:%M")
    slotMinutes = serializers.IntegerField(source="slot_minutes")
    maxBookingDays = serializers.IntegerField(source="max_booking_days")
