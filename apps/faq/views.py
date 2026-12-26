from drf_spectacular.utils import extend_schema
from rest_framework.response import Response

from apps.common.views import ApiView
from apps.faq.selectors import list_faq
from apps.faq.serializers import FaqItemSerializer


class FaqView(ApiView):
    access = {"GET": ("faq.read",)}

    @extend_schema(responses=FaqItemSerializer(many=True))
    def get(self, request):
        return Response(FaqItemSerializer(list_faq(request.user.business), many=True).data)
