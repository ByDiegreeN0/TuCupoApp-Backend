from django.conf import settings
from drf_spectacular.utils import extend_schema
from rest_framework.response import Response

from apps.businesses.selectors import find_business
from apps.businesses.serializers import BusinessSerializer
from apps.common.rate_limit import client_address, count_attempt
from apps.common.views import PublicView


class BusinessView(PublicView):
    """What a person sees of a business before creating an account in it."""

    @extend_schema(responses=BusinessSerializer)
    def get(self, request, code):
        count_attempt("business", client_address(request), settings.BUSINESS_LOOKUP_MAX_PER_IP)
        return Response(BusinessSerializer(find_business(code)).data)
