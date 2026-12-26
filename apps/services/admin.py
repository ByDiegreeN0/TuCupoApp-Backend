from django.contrib import admin

from apps.images.forms import ImageUploadForm
from apps.services.models import Service


class ServiceForm(ImageUploadForm):
    class Meta:
        model = Service
        fields = ("business", "name", "description", "image", "duration", "price", "active")


@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    form = ServiceForm
    fields = ("business", "name", "description", "image", "upload", "duration", "price", "active")
    list_display = ("name", "business", "duration", "price", "active")
    list_filter = ("business", "active")
    list_select_related = ("business",)
    search_fields = ("name__unaccent",)

    def get_readonly_fields(self, request, obj=None):
        """Its appointments would stay in the agenda of the previous one."""
        return ("business",) if obj else ()
