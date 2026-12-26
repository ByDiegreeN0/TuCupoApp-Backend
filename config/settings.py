"""
Django settings.

Everything that changes between environments comes from environment variables
(see .env.example). The safe value is always the default one.
"""

from datetime import timedelta
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from django.core.management.utils import get_random_secret_key

from config.env import env, env_bool, env_int, env_list

BASE_DIR = Path(__file__).resolve().parent.parent

# --------------------------------------------------------------- Environment
APP_ENV = env("APP_ENV", "production")
if APP_ENV not in {"development", "production"}:
    raise ImproperlyConfigured("APP_ENV must be development or production.")
IS_PRODUCTION = APP_ENV == "production"

DEBUG = env_bool("DEBUG", False)
if IS_PRODUCTION and DEBUG:
    raise ImproperlyConfigured("DEBUG cannot be true in production.")

SECRET_KEY = env("SECRET_KEY")
if not SECRET_KEY:
    if IS_PRODUCTION:
        raise ImproperlyConfigured("SECRET_KEY is required in production.")
    # Lasts until the next restart. It only closes Django Admin sessions: the
    # tokens of the app do not depend on it.
    SECRET_KEY = get_random_secret_key()

ALLOWED_HOSTS = env_list("ALLOWED_HOSTS")
if IS_PRODUCTION and not ALLOWED_HOSTS:
    # It would start and look healthy, but reject every request to its real address.
    raise ImproperlyConfigured("ALLOWED_HOSTS is required in production.")
# The container's own health check always calls the loopback address.
ALLOWED_HOSTS += ["localhost", "127.0.0.1"]
if not IS_PRODUCTION:
    ALLOWED_HOSTS.append("10.0.2.2")  # This computer, seen from the Android emulator.

# Address the phone uses to open this server. Image addresses are built with it.
PUBLIC_BASE_URL = env("PUBLIC_BASE_URL", "http://localhost:8000").rstrip("/")

# -------------------------------------------------------------- Applications
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.postgres",
    "corsheaders",
    "rest_framework",
    "drf_spectacular",
    "apps.common",
    "apps.businesses",
    "apps.accounts",
    "apps.services",
    "apps.appointments",
    "apps.dashboard",
    "apps.faq",
    "apps.images",
]

MIDDLEWARE = [
    "apps.common.middleware.UnreadBodyMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "apps.common.middleware.RequestSizeLimitMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
# The routes of the contract have no trailing slash and never redirect.
APPEND_SLASH = False

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

# ------------------------------------------------------------------ Database
# compose.yaml uses this password when there is no .env. Never valid in production.
LOCAL_DATABASE_PASSWORD = "local-only"  # noqa: S105
DATABASE_PASSWORD = env("POSTGRES_PASSWORD")
if IS_PRODUCTION and DATABASE_PASSWORD in {"", LOCAL_DATABASE_PASSWORD}:
    raise ImproperlyConfigured("Set your own POSTGRES_PASSWORD in production.")

# Below the 15 seconds the app waits. The entrypoint removes it for migrations.
STATEMENT_TIMEOUT_MS = env_int("POSTGRES_STATEMENT_TIMEOUT_MS", 12_000)


def answer_seconds(statement_timeout_ms: int) -> float | None:
    """One second more than PostgreSQL gives itself, for when it is not even able to stop."""
    return statement_timeout_ms / 1000 + 1 if statement_timeout_ms else None


DATABASE_ANSWER_SECONDS = answer_seconds(STATEMENT_TIMEOUT_MS)

DATABASES = {
    "default": {
        "ENGINE": "apps.common.postgres",
        "NAME": env("POSTGRES_DB", "mobileia"),
        "USER": env("POSTGRES_USER", "mobileia"),
        "PASSWORD": DATABASE_PASSWORD,
        "HOST": env("POSTGRES_HOST", "db"),
        "PORT": env("POSTGRES_PORT", "5432"),
        "CONN_MAX_AGE": 60,
        "CONN_HEALTH_CHECKS": True,
        "OPTIONS": {
            "connect_timeout": 5,
            "options": f"-c statement_timeout={STATEMENT_TIMEOUT_MS}",
        },
    }
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ------------------------------------------------------------ Authentication
AUTH_USER_MODEL = "accounts.User"
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 8},
    },
    {"NAME": "apps.accounts.validators.LettersAndNumbersValidator"},
]
SESSION_TOKEN_LIFETIME = timedelta(days=env_int("SESSION_TOKEN_DAYS", 30))

# Attempts allowed in each window of time.
RATE_LIMIT_WINDOW = timedelta(minutes=env_int("RATE_LIMIT_WINDOW_MINUTES", 15))
SIGN_IN_MAX_PER_ACCOUNT = env_int("SIGN_IN_MAX_PER_ACCOUNT", 10)
SIGN_IN_MAX_PER_IP = env_int("SIGN_IN_MAX_PER_IP", 100)
SIGN_UP_MAX_PER_IP = env_int("SIGN_UP_MAX_PER_IP", 30)
BUSINESS_LOOKUP_MAX_PER_IP = env_int("BUSINESS_LOOKUP_MAX_PER_IP", 100)

# ---------------------------------------------------------------------- API
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["apps.accounts.authentication.TokenAuthentication"],
    # Denied by default: a view that does not declare its permissions answers nobody.
    "DEFAULT_PERMISSION_CLASSES": ["apps.accounts.permissions.HasDeclaredPermission"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["apps.common.parsers.JSONParser"],
    "DEFAULT_CONTENT_NEGOTIATION_CLASS": "apps.common.negotiation.AlwaysJson",
    "DEFAULT_SCHEMA_CLASS": "apps.common.schema.Schema",
    "EXCEPTION_HANDLER": "apps.common.exceptions.exception_handler",
    "TEST_REQUEST_DEFAULT_FORMAT": "json",
}
SPECTACULAR_SETTINGS = {
    "TITLE": "MobileIA API",
    "DESCRIPTION": "Backend de la app de citas.",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "SWAGGER_UI_DIST": "https://cdn.jsdelivr.net/npm/swagger-ui-dist@5.36.0",
    "SERVE_AUTHENTICATION": [],
    "SERVE_PERMISSIONS": ["rest_framework.permissions.AllowAny"],
    "ENUM_NAME_OVERRIDES": {"AppointmentStatus": "apps.appointments.models.Status"},
}

# ------------------------------------------------------------------- Language
LANGUAGE_CODE = "es-co"
TIME_ZONE = "America/Bogota"
USE_I18N = True
USE_TZ = True

# --------------------------------------------------------------------- Files
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "/media/"
MEDIA_ROOT = env("MEDIA_ROOT", str(BASE_DIR / "media"))
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}
WHITENOISE_USE_FINDERS = DEBUG

MAX_JSON_BYTES = 1024 * 1024
MAX_IMAGE_BYTES = env_int("MAX_IMAGE_MB", 10) * 1024 * 1024
MAX_IMAGE_PIXELS = 50_000_000
# Stored images are reduced to this many pixels on their longest side.
STORED_IMAGE_SIDE = 1600

# ------------------------------------------------------------------ Security
# Only behind a proxy that sets X-Forwarded-For and X-Forwarded-Proto itself.
TRUST_PROXY_HEADERS = env_bool("TRUST_PROXY_HEADERS", False)
if TRUST_PROXY_HEADERS:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# Only browsers need this (Expo web). The phone app does not use CORS.
CORS_ALLOWED_ORIGINS = env_list("CORS_ALLOWED_ORIGINS")
CORS_URLS_REGEX = r"^/v1/.*$"

CSRF_TRUSTED_ORIGINS = [PUBLIC_BASE_URL]
X_FRAME_OPTIONS = "DENY"
SECURE_REFERRER_POLICY = "same-origin"
SESSION_COOKIE_SECURE = IS_PRODUCTION
CSRF_COOKIE_SECURE = IS_PRODUCTION
SECURE_SSL_REDIRECT = env_bool("SECURE_SSL_REDIRECT", IS_PRODUCTION)
SECURE_REDIRECT_EXEMPT = [r"^health$"]
SECURE_HSTS_SECONDS = env_int("SECURE_HSTS_SECONDS", 31_536_000 if IS_PRODUCTION else 0)
if IS_PRODUCTION and not PUBLIC_BASE_URL.startswith("https://"):
    raise ImproperlyConfigured("PUBLIC_BASE_URL must start with https:// in production.")

# ---------------------------------------------------------------------- Logs
# Requests are logged by path only: no headers, bodies or query strings, where
# tokens, passwords and personal data travel.
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "line": {"format": "{asctime} {levelname} {name} {message}", "style": "{"},
    },
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "line"}},
    "root": {"handlers": ["console"], "level": env("LOG_LEVEL", "INFO")},
    "loggers": {
        "django": {"handlers": ["console"], "level": "INFO", "propagate": False},
        # 4xx answers are part of the contract, not incidents.
        "django.request": {"handlers": ["console"], "level": "ERROR", "propagate": False},
    },
}
