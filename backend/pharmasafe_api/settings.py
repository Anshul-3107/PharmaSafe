"""
Django settings for PharmaSafe REST API.

Local development defaults (`PHARMASAFE_DEBUG=true`) keep Flutter emulator/device
testing seamless. Setting `PHARMASAFE_DEBUG=false` automatically enforces strict
production security (required secret key, restricted hosts/CORS, HTTPS/HSTS headers,
and secure cookies).
"""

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


DEBUG = _env_bool("PHARMASAFE_DEBUG", True)

_raw_secret = os.environ.get("PHARMASAFE_SECRET_KEY", "").strip()
if not DEBUG:
    if not _raw_secret or _raw_secret.startswith("django-insecure-") or len(_raw_secret) < 50:
        raise ImproperlyConfigured(
            "PHARMASAFE_SECRET_KEY must be set to a random >=50-char secret when PHARMASAFE_DEBUG=false."
        )
    SECRET_KEY = _raw_secret
else:
    SECRET_KEY = _raw_secret or "django-insecure-pharmasafe-dev-local-key-change-in-prod"

_raw_hosts = [
    h.strip()
    for h in os.environ.get("PHARMASAFE_ALLOWED_HOSTS", "").split(",")
    if h.strip()
]
if DEBUG:
    ALLOWED_HOSTS = _raw_hosts or ["*"]
else:
    ALLOWED_HOSTS = _raw_hosts or ["localhost", "127.0.0.1"]

# Optional API key check (when set, all inference endpoints require X-API-Key header)
PHARMASAFE_API_KEY = os.environ.get("PHARMASAFE_API_KEY", "").strip()

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "corsheaders",
    "rest_framework",
    "triage",
]

MIDDLEWARE = [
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

# CORS: open only in DEBUG mode unless explicit origins are supplied
_cors_origins = [
    x.strip()
    for x in os.environ.get("PHARMASAFE_CORS_ORIGINS", "").split(",")
    if x.strip()
]
if _cors_origins:
    CORS_ALLOWED_ORIGINS = _cors_origins
    CORS_ALLOW_ALL_ORIGINS = False
else:
    CORS_ALLOW_ALL_ORIGINS = DEBUG

# Browser & transport security headers
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
SECURE_REFERRER_POLICY = "same-origin"

if not DEBUG:
    SECURE_SSL_REDIRECT = _env_bool("PHARMASAFE_SSL_REDIRECT", True)
    SECURE_HSTS_SECONDS = int(os.environ.get("PHARMASAFE_HSTS_SECONDS", "31536000"))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    if _env_bool("PHARMASAFE_BEHIND_PROXY", False):
        SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

REST_FRAMEWORK = {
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
        "anon": os.environ.get("PHARMASAFE_THROTTLE_ANON", "120/min"),
        "triage_text": os.environ.get("PHARMASAFE_THROTTLE_TEXT", "60/min"),
        "vision_inference": os.environ.get("PHARMASAFE_THROTTLE_VISION", "20/min"),
    },
}
