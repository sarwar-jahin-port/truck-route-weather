"""Django settings, read from the environment. See docs/operations.md."""

import os
from pathlib import Path

from config.env import env_bool, env_list, env_required, env_url

BASE_DIR = Path(__file__).resolve().parent.parent

DEBUG = env_bool("DJANGO_DEBUG")
SECRET_KEY = "local-development-only" if DEBUG else env_required("DJANGO_SECRET_KEY")
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS")
CORS_ALLOWED_ORIGINS = env_list("CORS_ALLOWED_ORIGINS")
CORS_EXPOSE_HEADERS = ["Retry-After", "X-Request-ID"]

ROUTING_BASE_URL = env_url("ROUTING_BASE_URL", default="https://router.project-osrm.org")
WEATHER_BASE_URL = env_url("WEATHER_BASE_URL", default="https://api.open-meteo.com")
WEATHER_API_KEY = os.environ.get("WEATHER_API_KEY", "").strip()
GEOCODING_BASE_URL = env_url("GEOCODING_BASE_URL", default="https://photon.komoot.io")
GEOCODING_FALLBACK_BASE_URL = env_url(
    "GEOCODING_FALLBACK_BASE_URL", default="https://geocoding-api.open-meteo.com"
)

# The header in which the hosting proxy puts the visitor's address. Empty without a proxy.
VISITOR_ADDRESS_HEADER = os.environ.get("VISITOR_ADDRESS_HEADER", "").strip()

INSTALLED_APPS = [
    "corsheaders",
    "rest_framework",
    "drf_spectacular",
    "planner",
]

MIDDLEWARE = [
    "planner.api.request_id.RequestIdMiddleware",
    "django.middleware.gzip.GZipMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.common.CommonMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

# Nothing is stored, so there is no database. See decision 11 in docs/decisions.md.
DATABASES: dict[str, dict[str, str]] = {}

# Only the API reference is a page.
TEMPLATES = [{"BACKEND": "django.template.backends.django.DjangoTemplates", "APP_DIRS": True}]

USE_TZ = True
TIME_ZONE = "UTC"

REST_FRAMEWORK = {
    # There are no accounts, so Django's auth app is not installed.
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": [],
    "UNAUTHENTICATED_USER": None,
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["planner.api.inputs.SmallJSONParser"],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "EXCEPTION_HANDLER": "planner.api.errors.handle_error",
    "DEFAULT_THROTTLE_CLASSES": ["planner.api.throttles.VisitorThrottle"],
    "DEFAULT_THROTTLE_RATES": {"places": "60/min", "plan": "20/min"},
}

SPECTACULAR_SETTINGS = {
    "TITLE": "Truck route weather API",
    "DESCRIPTION": "Plans truck routes using the weather expected on arrival at each point.",
    "VERSION": "1.0.0",
    "OAS_VERSION": "3.1.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "ENUM_NAME_OVERRIDES": {"RiskLevelName": "planner.api.schema.LEVEL_NAMES"},
}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {"request_id": {"()": "planner.api.request_id.RequestIdFilter"}},
    "formatters": {
        "line": {"format": "{levelname} [{request_id}] {name}: {message}", "style": "{"},
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "filters": ["request_id"],
            "formatter": "line",
        },
    },
    "root": {"handlers": ["console"], "level": "INFO"},
    "loggers": {
        # Its messages contain full addresses, and those contain trip locations.
        "httpx": {"level": "WARNING"},
        # The access log already lists requests that were refused.
        "django.request": {"level": "ERROR"},
    },
}
