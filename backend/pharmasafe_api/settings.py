"""Shared settings. Direct ASGI/WSGI startup defaults to production."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BASE_DIR.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def _env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


ENVIRONMENT = os.environ.get("PHARMASAFE_ENV", "production").strip().lower()
if ENVIRONMENT not in {"development", "production"}:
    raise ImproperlyConfigured("PHARMASAFE_ENV must be development or production.")

if ENVIRONMENT == "development":
    from .development import ALLOWED_HOSTS, DEBUG, SECRET_KEY
else:
    from .production import (
        ALLOWED_HOSTS, CSRF_COOKIE_SECURE, DEBUG, SECRET_KEY,
        SECURE_HSTS_INCLUDE_SUBDOMAINS, SECURE_HSTS_PRELOAD, SECURE_HSTS_SECONDS,
        SECURE_SSL_REDIRECT, SESSION_COOKIE_SECURE,
    )
    if _env_bool("PHARMASAFE_BEHIND_PROXY", False):
        SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# Development can opt back into V1. Production always follows the pinned registry.
MODE1_VERSION = "v1"
if ENVIRONMENT == "development":
    candidate = PROJECT_ROOT / "artifacts/mode1_symptom_triage_v4/best_mode1_triage.joblib"
    MODE1_VERSION = os.environ.get(
        "PHARMASAFE_DEV_MODE1", "v4" if candidate.is_file() else "v1"
    ).strip().lower()
    if MODE1_VERSION not in {"v1", "v4"}:
        raise ImproperlyConfigured("PHARMASAFE_DEV_MODE1 must be v1 or v4.")

MODE2_VERSION = "v3"
if ENVIRONMENT == "development":
    mode2_candidate = PROJECT_ROOT / "artifacts/mode2_convnext_tiny_v4/candidate.json"
    MODE2_VERSION = os.environ.get(
        "PHARMASAFE_DEV_MODE2", "v4" if mode2_candidate.is_file() else "v3"
    ).strip().lower()
    if MODE2_VERSION not in {"v3", "v4", "v5.1", "v5.2"}:
        raise ImproperlyConfigured("PHARMASAFE_DEV_MODE2 must be v3, v4, v5.1 or v5.2.")

# Optional API key check (when set, all inference endpoints require X-API-Key header)
PHARMASAFE_API_KEY = os.environ.get("PHARMASAFE_API_KEY", "").strip()

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "triage",  # Register the loopback-only runserver before staticfiles.
    "django.contrib.staticfiles",
    "corsheaders",
    "rest_framework",
]

MIDDLEWARE = [
    "triage.privacy.PrivateApiMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "pharmasafe_api.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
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

WSGI_APPLICATION = "pharmasafe_api.wsgi.application"
ASGI_APPLICATION = "pharmasafe_api.asgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Allow up to 12 MB image uploads from mobile cameras without buffering unbounded payloads
DATA_UPLOAD_MAX_MEMORY_SIZE = 13 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 13 * 1024 * 1024
PHARMASAFE_MAX_IMAGE_PIXELS = 25_000_000  # 25 MP cap to prevent decompression bombs

# Native Android does not require browser CORS access.
CORS_ALLOWED_ORIGINS = [
    x.strip()
    for x in os.environ.get("PHARMASAFE_CORS_ORIGINS", "").split(",")
    if x.strip()
]
CORS_ALLOW_ALL_ORIGINS = False

# Browser & transport security headers
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
SECURE_REFERRER_POLICY = "same-origin"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["triage.authentication.MobileAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated", "triage.permissions.OptionalAPIKeyPermission"],
    "NUM_PROXIES": 0,
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
    ],
    "DEFAULT_PARSER_CLASSES": [
        "rest_framework.parsers.JSONParser",
        "rest_framework.parsers.FormParser",
        "rest_framework.parsers.MultiPartParser",
    ],
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.ScopedRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "login": "10/min",
        "register": "5/hour",
        "anon": os.environ.get("PHARMASAFE_THROTTLE_ANON", "120/min"),
        "triage_text": os.environ.get("PHARMASAFE_THROTTLE_TEXT", "60/min"),
        "vision_inference": os.environ.get("PHARMASAFE_THROTTLE_VISION", "20/min"),
    },
}


# One running job per lane, plus a bounded number of pending jobs.
def _bounded_int(name, default, minimum, maximum):
    try:
        value = int(os.environ.get("PHARMASAFE_" + name, default))
    except ValueError:
        raise ImproperlyConfigured(f"{name} must be an integer.") from None
    if not minimum <= value <= maximum:
        raise ImproperlyConfigured(f"{name} must be between {minimum} and {maximum}.")
    return value


VISION_QUEUE_SIZE = _bounded_int("VISION_QUEUE_SIZE", 2, 0, 8)
TEXT_QUEUE_SIZE = _bounded_int("TEXT_QUEUE_SIZE", 4, 0, 16)
INFERENCE_QUEUE_SECONDS = _bounded_int("INFERENCE_QUEUE_SECONDS", 5, 1, 10)
VISION_TIMEOUT_SECONDS = _bounded_int("VISION_TIMEOUT_SECONDS", 38, INFERENCE_QUEUE_SECONDS, 40)
TEXT_TIMEOUT_SECONDS = _bounded_int("TEXT_TIMEOUT_SECONDS", 15, INFERENCE_QUEUE_SECONDS, 18)

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {"private_request": {"()": "triage.privacy.RequestLogFilter"}},
    "handlers": {
        "alerts": {"class": "logging.StreamHandler", "formatter": "alerts"},
        "private_console": {"class": "logging.StreamHandler", "filters": ["private_request"]}
    },
    "loggers": {
        name: {"handlers": ["private_console"], "level": "INFO", "propagate": False}
        for name in ("django.server", "django.request", "django.security")
    },
}
LOGGING["formatters"] = {"alerts": {"format": "%(asctime)s %(levelname)s %(message)s"}}
LOGGING["loggers"]["pharmasafe.alerts"] = {
    "handlers": ["alerts"], "level": "WARNING", "propagate": False,
}
