from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.response import Response

from apps.accounts import selectors, serializers, services
from apps.common.pagination import page_schema, paginate
from apps.common.rate_limit import client_address
from apps.common.views import ApiView


class PublicView(ApiView):
    """Without a session: an old token in the header is ignored."""

    authentication_classes = ()
    permission_classes = ()


def _session(user, token) -> dict:
    return serializers.SessionSerializer(user, context={"token": token}).data


class SignInView(PublicView):
    @extend_schema(request=serializers.SignInBody, responses={200: serializers.SessionSerializer})
    def post(self, request):
        data = self.read_body(serializers.SignInBody)
        return Response(_session(*services.sign_in(**data, address=client_address(request))))


class SignUpView(PublicView):
    @extend_schema(request=serializers.SignUpBody, responses={201: serializers.SessionSerializer})
    def post(self, request):
        data = self.read_body(serializers.SignUpBody)
        user, token = services.sign_up(**data, address=client_address(request))
        return Response(_session(user, token), status=status.HTTP_201_CREATED)


class PermissionsView(ApiView):
    access = {"GET": ()}

    @extend_schema(responses=serializers.AccessSerializer)
    def get(self, request):
        return Response(serializers.AccessSerializer(request.user).data)


class SignOutView(ApiView):
    access = {"POST": ()}

    @extend_schema(request=None, responses={204: None})
    def post(self, request):
        request.auth.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class AccountView(ApiView):
    access = {"GET": ("account.read",), "PUT": ("account.write",)}

    @extend_schema(responses=serializers.AccountSerializer)
    def get(self, request):
        return Response(serializers.AccountSerializer(request.user).data)

    @extend_schema(request=serializers.AccountBody, responses=serializers.AccountSerializer)
    def put(self, request):
        account = services.update_account(request.user, **self.read_body(serializers.AccountBody))
        return Response(serializers.AccountSerializer(account).data)


class ClientsView(ApiView):
    access = {"GET": ("clients.read",)}

    @extend_schema(
        operation_id="clients_list",
        parameters=[serializers.ClientsQuery],
        responses=page_schema(serializers.ClientSerializer),
    )
    def get(self, request):
        query = self.read_query(serializers.ClientsQuery)
        found = selectors.list_clients(query.get("search", ""))

        def serialize(clients):
            return serializers.ClientSerializer(clients, many=True).data

        return Response(paginate(found, query["page"], serialize))


class ClientView(ApiView):
    access = {"GET": ("clients.read",)}

    @extend_schema(responses=serializers.ClientDetailSerializer)
    def get(self, request, id):
        return Response(serializers.ClientDetailSerializer(selectors.get_client(id)).data)
