from django import forms
from django.contrib import admin

from apps.appointments.models import Appointment, AppointmentChange, BusinessHours

DAYS = (
    (1, "Lunes"),
    (2, "Martes"),
    (3, "Miércoles"),
    (4, "Jueves"),
    (5, "Viernes"),
    (6, "Sábado"),
    (0, "Domingo"),
)


class BusinessHoursForm(forms.ModelForm):
    days = forms.TypedMultipleChoiceField(
        label="Días de atención", choices=DAYS, coerce=int, widget=forms.CheckboxSelectMultiple
    )

    class Meta:
        model = BusinessHours
        fields = ("days", "opens_at", "closes_at", "slot_minutes", "max_booking_days")

    def clean_days(self):
        return sorted(self.cleaned_data["days"])


@admin.register(BusinessHours)
class BusinessHoursAdmin(admin.ModelAdmin):
    """There is only one: it is edited, never added or deleted."""

    form = BusinessHoursForm
    list_display = ("__str__", "slot_minutes", "max_booking_days")

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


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
    list_display = ("start", "client", "service", "status", "price")
    list_filter = ("status", "service")
    list_select_related = ("client", "service")
    search_fields = ("client__name__unaccent", "client__email", "client__phone")
    date_hierarchy = "start"
    inlines = (ChangesInline,)
