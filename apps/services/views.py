from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.response import Response

from apps.common.views import ApiView
from apps.services import selectors, services
from apps.services.serializers import RemovalSerializer, ServiceBody, ServiceSerializer


class ServicesView(ApiView):
    access = {"GET": ("services.read",), "POST": ("services.write",)}

    @extend_schema(
        parameters=[OpenApiParameter("includeInactive", bool)],
        responses=ServiceSerializer(many=True),
    )
    def get(self, request):
        wanted = request.query_params.get("includeInactive") == "true"
        found = selectors.list_services(
            request.user.business,
            include_inactive=wanted and request.user.can("services.write"),
        )
        return Response(ServiceSerializer(found, many=True).data)

    @extend_schema(request=ServiceBody, responses={201: ServiceSerializer})
    def post(self, request):
        service = services.create_service(request.user.business, **self.read_body(ServiceBody))
        return Response(ServiceSerializer(service).data, status=status.HTTP_201_CREATED)


class ServiceView(ApiView):
    access = {
        "GET": ("services.read",),
        "PUT": ("services.write",),
        "DELETE": ("services.write",),
    }

    @extend_schema(responses=ServiceSerializer)
    def get(self, request, id):
        return Response(ServiceSerializer(selectors.get_visible_service(request.user, id)).data)

    @extend_schema(request=ServiceBody, responses=ServiceSerializer)
    def put(self, request, id):
        business = request.user.business
        selectors.get_service(business, id)
        service = services.replace_service(business, id, **self.read_body(ServiceBody))
        return Response(ServiceSerializer(service).data)

    @extend_schema(responses=RemovalSerializer)
    def delete(self, request, id):
        return Response({"result": services.remove_service(request.user.business, id).value})
