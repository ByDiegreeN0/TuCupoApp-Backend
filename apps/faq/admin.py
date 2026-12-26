from django.contrib import admin

from apps.faq.models import FaqItem


@admin.register(FaqItem)
class FaqItemAdmin(admin.ModelAdmin):
    list_display = ("question", "business", "position")
    list_filter = ("business",)
    list_select_related = ("business",)
    list_editable = ("position",)
    search_fields = ("question__unaccent",)
