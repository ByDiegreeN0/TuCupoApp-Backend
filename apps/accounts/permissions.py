from rest_framework.exceptions import NotFound
from rest_framework.permissions import BasePermission

from apps.accounts.models import User


class HasDeclaredPermission(BasePermission):
    """Applies the "access" table of each view. What is not declared is denied."""

    def has_permission(self, request, view):
        if not isinstance(request.user, User):
            return False
        method = "GET" if request.method == "HEAD" else request.method
        required = view.access.get(method)
        if required is None:
            raise NotFound
        return required == () or request.user.can(*required)
