"""Accounts, what each one may do, and their open sessions."""

import uuid
from functools import cached_property

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.db import models
from django.db.models.functions import Lower
from django.utils import timezone

from apps.images.validators import validate_reference

ADMIN, CLIENT = "ADMIN", "CLIENT"


class Permission(models.Model):
    """Something that can be done. The code is the one the app and the views use."""

    code = models.CharField("código", max_length=60, unique=True)

    class Meta:
        verbose_name = "permiso"
        ordering = ("id",)

    def __str__(self):
        return self.code


class Role(models.Model):
    """A named group of permissions. Nothing is authorized by its name."""

    code = models.CharField("código", max_length=30, unique=True)
    name = models.CharField("nombre", max_length=60)
    permissions = models.ManyToManyField(Permission, verbose_name="permisos", blank=True)

    class Meta:
        verbose_name = "rol"
        verbose_name_plural = "roles"
        ordering = ("id",)

    def __str__(self):
        return self.name


class UserManager(BaseUserManager):
    def create_user(self, email: str, password: str | None = None, **fields) -> User:
        user = self.model(email=email, **fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email: str, password: str | None = None, **fields) -> User:
        """
        Used by "createsuperuser": manages every business in Django Admin. To enter the
        app too, choose a business for it there.
        """
        fields = {"is_staff": True, "is_superuser": True, **fields}
        user = self.create_user(email, password, **fields)
        user.roles.add(Role.objects.get(code=ADMIN))
        return user

    def get_by_natural_key(self, email: str) -> User:
        return self.get(email=email.strip().lower())


class User(AbstractBaseUser, PermissionsMixin):
    """An account. PermissionsMixin only serves Django Admin: the API uses the roles."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField("correo", unique=True)
    name = models.CharField("nombre", max_length=80)
    phone = models.CharField("teléfono", max_length=10)
    photo = models.CharField(
        "foto",
        max_length=500,
        blank=True,
        validators=[validate_reference],
        help_text="Imagen guardada o dirección web.",
    )
    birth_date = models.DateField("fecha de nacimiento", null=True, blank=True)
    notes = models.TextField(
        "notas internas", blank=True, help_text="Solo las ve el negocio, nunca el cliente."
    )
    registered_at = models.DateTimeField("registro", default=timezone.now, editable=False)
    business = models.ForeignKey(
        "businesses.Business",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="accounts",
        verbose_name="negocio",
        help_text="Vacío solo en las cuentas que administran la plataforma: no entran a la app.",
    )
    roles = models.ManyToManyField(Role, verbose_name="roles", blank=True, related_name="users")
    is_active = models.BooleanField(
        "activa", default=True, help_text="Desmárcala para impedir la entrada sin borrar datos."
    )
    is_staff = models.BooleanField(
        "entra a Django Admin", default=False, help_text="Allí se ven todos los negocios."
    )

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ("name", "phone")

    objects = UserManager()

    class Meta:
        verbose_name = "cuenta"
        ordering = ("name", "id")
        constraints = (
            models.CheckConstraint(
                condition=models.Q(email=Lower("email")), name="user_email_lowercase"
            ),
        )

    def __str__(self):
        return f"{self.name} ({self.email})"

    def save(self, *args, **kwargs):
        self.email = self.email.strip().lower()
        super().save(*args, **kwargs)

    @cached_property
    def role_codes(self) -> list[str]:
        return list(self.roles.values_list("code", flat=True))

    @cached_property
    def permission_codes(self) -> list[str]:
        """Read from the database once per request."""
        granted = Permission.objects.filter(role__users=self).distinct()
        return list(granted.values_list("code", flat=True))

    def can(self, *permissions: str) -> bool:
        """Whether it has at least one of the permissions."""
        return any(permission in self.permission_codes for permission in permissions)


class SessionToken(models.Model):
    """An open session: one per device. The token itself is never stored."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="session_tokens")
    token_hash = models.CharField(max_length=64, unique=True)
    created_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField()

    def __str__(self):
        return f"{self.user_id}: {self.expires_at:%Y-%m-%d}"
