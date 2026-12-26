from django import forms
from django.contrib import admin

from apps.common.errors import ApiError
from apps.images.services import store_image
from apps.services.models import Service


class ServiceForm(forms.ModelForm):
    upload = forms.FileField(
        label="Subir imagen", required=False, help_text="JPEG, PNG o WebP. Reemplaza la actual."
    )

    class Meta:
        model = Service
        fields = ("name", "description", "image", "duration", "price", "active")

    def clean(self):
        data = super().clean()
        file = data.get("upload")
        if file and not self.errors:
            try:
                data["image"] = store_image(file, size=file.size)
            except ApiError as error:
                self.add_error("upload", error.message)
        return data


@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    form = ServiceForm
    fields = ("name", "description", "image", "upload", "duration", "price", "active")
    list_display = ("name", "duration", "price", "active")
    list_filter = ("active",)
    search_fields = ("name__unaccent",)
