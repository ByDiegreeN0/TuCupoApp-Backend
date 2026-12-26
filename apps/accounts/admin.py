from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import Group

from apps.accounts.forms import (
    AccountChangeForm,
    AccountCreationForm,
    AccountPasswordForm,
    LimitedSignInForm,
)
from apps.accounts.models import ADMIN, CLIENT, Role, User

admin.site.site_header = "Citas"
admin.site.site_title = "Citas"
admin.site.index_title = "Administración"
admin.site.login_form = LimitedSignInForm

# The API uses its own roles. Groups would only confuse.
admin.site.unregister(Group)


@admin.register(User)
class AccountAdmin(UserAdmin):
    form = AccountChangeForm
    add_form = AccountCreationForm
    change_password_form = AccountPasswordForm

    list_display = ("name", "email", "phone", "business", "is_active", "registered_at")
    list_filter = ("business", "roles", "is_active")
    list_select_related = ("business",)
    search_fields = ("name__unaccent", "email", "phone")
    ordering = ("name",)
    readonly_fields = ("registered_at",)
    filter_horizontal = ()
    fieldsets = (
        (None, {"fields": ("email", "password", "name", "phone", "photo", "birth_date")}),
        ("Solo para el negocio", {"fields": ("notes", "registered_at")}),
        ("Acceso", {"fields": ("business", "roles", "is_active", "is_staff", "is_superuser")}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": (
                    "email",
                    "name",
                    "phone",
                    "business",
                    "roles",
                    "usable_password",
                    "password1",
                    "password2",
                ),
            },
        ),
    )

    def get_changeform_initial_data(self, request):
        return {"roles": Role.objects.filter(code=CLIENT)}


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ("name", "code")
    filter_horizontal = ("permissions",)

    # Signing up, the list of clients and "createsuperuser" look for these two by code.
    # Their name and permissions can change.

    def get_readonly_fields(self, request, obj=None):
        return ("code",) if self.is_required(obj) else ()

    def has_delete_permission(self, request, obj=None):
        return super().has_delete_permission(request, obj) and not self.is_required(obj)

    @staticmethod
    def is_required(role: Role | None) -> bool:
        return role is not None and role.code in {ADMIN, CLIENT}
