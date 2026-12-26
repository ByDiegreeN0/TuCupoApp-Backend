"""Routes. Those of the API are the ones of the contract, without a trailing slash."""

from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.generic import RedirectView
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from apps.accounts.views import (
    AccountView,
    ClientsView,
    ClientView,
    PermissionsView,
    SignInView,
    SignOutView,
    SignUpView,
)
from apps.appointments.views import (
    AppointmentsView,
    AppointmentView,
    AvailabilityView,
    BusinessHoursView,
    CancelAppointmentView,
    CompleteAppointmentView,
)
from apps.businesses.views import BusinessView
from apps.common.views import health, not_found
from apps.dashboard.views import DashboardView
from apps.faq.views import FaqView
from apps.images.references import FILE_NAME
from apps.images.views import ImagesView, serve_image
from apps.services.views import ServicesView, ServiceView

api_urlpatterns = [
    path("auth/sign-in", SignInView.as_view()),
    path("auth/sign-up", SignUpView.as_view()),
    path("auth/permissions", PermissionsView.as_view()),
    path("auth/sign-out", SignOutView.as_view()),
    path("businesses/<str:code>", BusinessView.as_view()),
    path("services", ServicesView.as_view()),
    path("services/<str:id>", ServiceView.as_view()),
    path("appointments", AppointmentsView.as_view()),
    path("appointments/<str:id>", AppointmentView.as_view()),
    path("appointments/<str:id>/complete", CompleteAppointmentView.as_view()),
    path("appointments/<str:id>/cancel", CancelAppointmentView.as_view()),
    path("business-hours", BusinessHoursView.as_view()),
    path("availability", AvailabilityView.as_view()),
    path("clients", ClientsView.as_view()),
    path("clients/<str:id>", ClientView.as_view()),
    path("dashboard", DashboardView.as_view()),
    path("account", AccountView.as_view()),
    path("faq", FaqView.as_view()),
    path("images", ImagesView.as_view()),
]

docs_urlpatterns = [
    path("v1/schema", SpectacularAPIView.as_view(), name="schema"),
    path("v1/docs", SpectacularSwaggerView.as_view(url_name="schema")),
]

urlpatterns = [
    path("v1/", include(api_urlpatterns)),
    path("health", health),
    re_path(rf"^media/images/(?P<file_name>{FILE_NAME})$", serve_image),
    path("admin", RedirectView.as_view(url="/admin/")),
    path("admin/", admin.site.urls),
    # The interactive documentation, only while developing.
    *([] if settings.IS_PRODUCTION else docs_urlpatterns),
    # Also in debug mode, where Django would answer with its own page.
    re_path(r"", not_found),
]

handler400 = "apps.common.views.bad_request"
handler404 = "apps.common.views.not_found"
handler500 = "apps.common.views.server_error"
