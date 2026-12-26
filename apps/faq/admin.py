from django.contrib import admin

from apps.faq.models import FaqItem


@admin.register(FaqItem)
class FaqItemAdmin(admin.ModelAdmin):
    list_display = ("question", "position")
    list_editable = ("position",)
    search_fields = ("question__unaccent",)
