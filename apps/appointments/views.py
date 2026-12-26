from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.response import Response

from apps.appointments import selectors, services
from apps.appointments.serializers import (
    AppointmentBody,
    AppointmentSerializer,
    AppointmentsQuery,
    AvailabilityQuery,
    BusinessHoursSerializer,
    CancelBody,
)
from apps.common.dates import format_instant
from apps.common.pagination import page_schema, paginate
from apps.common.views import ApiView


def _serialize(appointments):
    return AppointmentSerializer(appointments, many=True).data


class AppointmentsView(ApiView):
    access = {
        "GET": ("appointments.read", "appointments.own.read"),
        "POST": ("appointments.own.create",),
    }

    @extend_schema(
        operation_id="appointments_list",
        parameters=[AppointmentsQuery],
        responses=page_schema(AppointmentSerializer),
    )
    def get(self, request):
        filters = self.read_query(AppointmentsQuery)
        page = filters.pop("page")
        found = selectors.list_appointments(request.user, **filters)
        return Response(paginate(found, page, _serialize))

    @extend_schema(
        request=AppointmentBody,
        responses={201: AppointmentSerializer, 200: AppointmentSerializer},
    )
    def post(self, request):
        data = self.read_body(AppointmentBody)
        appointment, is_new = services.book_appointment(client=request.user, **data)
        return Response(
            AppointmentSerializer(appointment).data,
            status=status.HTTP_201_CREATED if is_new else status.HTTP_200_OK,
        )


class AppointmentView(ApiView):
    access = {
        "GET": ("appointments.read", "appointments.own.read"),
        "PATCH": ("appointments.write",),
    }

    @extend_schema(responses=AppointmentSerializer)
    def get(self, request, id):
        return Response(AppointmentSerializer(selectors.get_appointment(request.user, id)).data)

    @extend_schema(request=AppointmentBody(partial=True), responses=AppointmentSerializer)
    def patch(self, request, id):
        changes = self.read_body(AppointmentBody, partial=True)
        appointment = services.edit_appointment(id, author=request.user, **changes)
        return Response(AppointmentSerializer(appointment).data)


class CompleteAppointmentView(ApiView):
    access = {"POST": ("appointments.write",)}

    @extend_schema(request=None, responses=AppointmentSerializer)
    def post(self, request, id):
        appointment = services.complete_appointment(id, author=request.user)
        return Response(AppointmentSerializer(appointment).data)


class CancelAppointmentView(ApiView):
    access = {"POST": ("appointments.write", "appointments.own.cancel")}

    @extend_schema(request=CancelBody, responses=AppointmentSerializer)
    def post(self, request, id):
        reason = self.read_body(CancelBody)["reason"]
        appointment = services.cancel_appointment(id, author=request.user, reason=reason)
        return Response(AppointmentSerializer(appointment).data)


class BusinessHoursView(ApiView):
    access = {"GET": ()}

    @extend_schema(responses=BusinessHoursSerializer)
    def get(self, request):
        return Response(BusinessHoursSerializer(selectors.get_business_hours()).data)


class AvailabilityView(ApiView):
    access = {"GET": ("appointments.own.create", "appointments.write")}

    @extend_schema(
        parameters=[AvailabilityQuery],
        responses={(200, "application/json"): {"type": "array", "items": {"type": "string"}}},
    )
    def get(self, request):
        times = selectors.free_times(request.user, **self.read_query(AvailabilityQuery))
        return Response([format_instant(start) for start in times])
