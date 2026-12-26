from drf_spectacular.utils import extend_schema
from rest_framework.response import Response

from apps.common.views import ApiView
from apps.dashboard.selectors import summarize
from apps.dashboard.serializers import DashboardQuery, DashboardSerializer


class DashboardView(ApiView):
    access = {"GET": ("dashboard.read",)}

    @extend_schema(parameters=[DashboardQuery], responses=DashboardSerializer)
    def get(self, request):
        summary = summarize(request.user.business, **self.read_query(DashboardQuery))
        return Response(DashboardSerializer(summary).data)
