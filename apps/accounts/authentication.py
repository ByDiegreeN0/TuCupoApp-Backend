from drf_spectacular.extensions import OpenApiAuthenticationExtension
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed

from apps.accounts.selectors import find_session


class TokenAuthentication(BaseAuthentication):
    """ "Authorization: Bearer <token>"."""

    def authenticate(self, request):
        header = get_authorization_header(request).split()
        if not header:
            return None
        session = None
        if len(header) == 2 and header[0].lower() == b"bearer":
            session = find_session(header[1])
        if session is None:
            raise AuthenticationFailed
        return session.user, session

    def authenticate_header(self, request):
        return "Bearer"


class TokenScheme(OpenApiAuthenticationExtension):
    target_class = TokenAuthentication
    name = "token"

    def get_security_definition(self, auto_schema):
        return {"type": "http", "scheme": "bearer"}
