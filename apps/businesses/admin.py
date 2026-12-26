from django import forms
from django.contrib import admin

from apps.businesses.models import Business, normalize_code
from apps.images.forms import ImageUploadForm

DAYS = (
    (1, "Lunes"),
    (2, "Martes"),
    (3, "Miércoles"),
    (4, "Jueves"),
    (5, "Viernes"),
    (6, "Sábado"),
    (0, "Domingo"),
)


class BusinessForm(ImageUploadForm):
    image_field = "logo"

    days = forms.TypedMultipleChoiceField(
        label="Días de atención",
        choices=DAYS,
        coerce=int,
        widget=forms.CheckboxSelectMultiple,
        initial=[1, 2, 3, 4, 5, 6],
    )

    class Meta:
        model = Business
        fields = "__all__"
        widgets = {"primary": forms.TextInput(attrs={"type": "color"})}

    def clean_code(self):
        return normalize_code(self.cleaned_data["code"])

    def clean_primary(self):
        return self.cleaned_data["primary"].lower()

    def clean_days(self):
        return sorted(self.cleaned_data["days"])


@admin.register(Business)
class BusinessAdmin(admin.ModelAdmin):
    form = BusinessForm
    list_display = ("name", "code", "mode", "primary")
    search_fields = ("name__unaccent", "code")
    fieldsets = (
        (None, {"fields": ("name", "code", "tagline", "logo", "upload")}),
        ("Colores", {"fields": ("mode", "primary")}),
        (
            "Horario de atención",
            {"fields": ("days", "opens_at", "closes_at", "slot_minutes", "max_booking_days")},
        ),
    )
