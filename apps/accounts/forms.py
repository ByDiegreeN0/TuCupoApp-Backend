"""Forms of Django Admin for accounts."""

from django import forms
from django.contrib.admin.forms import AdminAuthenticationForm
from django.contrib.auth.forms import (
    AdminPasswordChangeForm,
    AdminUserCreationForm,
    UserChangeForm,
)

from apps.accounts.models import User
from apps.accounts.services import close_all_sessions, count_sign_in, forget_sign_in
from apps.accounts.validators import clean_phone
from apps.common.errors import ApiError
from apps.common.rate_limit import client_address


class PersonForm(forms.ModelForm):
    """Same formats as in the app."""

    # Longer than the column, because the spaces are removed afterwards.
    phone = forms.CharField(label="Teléfono", max_length=20)

    def clean_email(self):
        return self.cleaned_data["email"].strip().lower()

    def clean_phone(self):
        return clean_phone(self.cleaned_data["phone"])

    def clean(self):
        data = super().clean()
        if "business" not in data:
            return data
        business = data["business"]
        if business is None and not data.get("is_staff"):
            self.add_error("business", "Elige a qué negocio pertenece.")
        # Its appointments would stay in the agenda of the previous one.
        changed = not self.instance._state.adding and "business" in self.changed_data
        if changed and self.instance.appointments.exists():
            self.add_error("business", "Ya tiene citas: no puede cambiar de negocio.")
        return data


class AccountCreationForm(PersonForm, AdminUserCreationForm):
    class Meta:
        model = User
        fields = ("email", "name", "phone", "business", "roles")


class AccountChangeForm(PersonForm, UserChangeForm):
    class Meta:
        model = User
        fields = "__all__"  # noqa: DJ007 - The admin decides which ones are shown.


class AccountPasswordForm(AdminPasswordChangeForm):
    def save(self, commit=True):
        """Whoever had the old password stops being inside."""
        user = super().save(commit)
        close_all_sessions(user)
        return user


class LimitedSignInForm(AdminAuthenticationForm):
    """The entrance of Django Admin shares the limit of attempts of the app."""

    def clean(self):
        email = self.cleaned_data.get("username", "").strip().lower()
        address = client_address(self.request)
        try:
            count_sign_in(email, address)
        except ApiError as error:
            raise forms.ValidationError(error.message) from error
        data = super().clean()
        forget_sign_in(email, address)
        return data
