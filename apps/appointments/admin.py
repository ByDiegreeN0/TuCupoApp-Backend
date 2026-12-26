from django.contrib import admin

from apps.appointments.models import Appointment, AppointmentChange


class ReadOnly:
    """Changes go through the app, which applies the rules and keeps the history."""

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class ChangesInline(ReadOnly, admin.TabularInline):
    model = AppointmentChange
    extra = 0


@admin.register(Appointment)
class AppointmentAdmin(ReadOnly, admin.ModelAdmin):
    list_display = ("start", "business", "client", "service", "status", "price")
    list_filter = ("business", "status", "service")
    list_select_related = ("business", "client", "service")
    search_fields = ("client__name__unaccent", "client__email", "client__phone")
    date_hierarchy = "start"
    inlines = (ChangesInline,)
