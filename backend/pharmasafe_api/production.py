"""Fail closed when deployment configuration is incomplete."""
import os

from django.core.exceptions import ImproperlyConfigured

DEBUG = False
SECRET_KEY = os.environ.get("PHARMASAFE_SECRET_KEY", "").strip()
if (
    len(SECRET_KEY) < 50
    or len(set(SECRET_KEY)) < 5
    or SECRET_KEY.lower().startswith(("django-insecure-", "replace-with-", "changeme"))
):
    raise ImproperlyConfigured("Set PHARMASAFE_SECRET_KEY to a random secret of at least 50 characters.")

ALLOWED_HOSTS = [
    host.strip() for host in os.environ.get("PHARMASAFE_ALLOWED_HOSTS", "").split(",")
    if host.strip()
]
if not ALLOWED_HOSTS or any("*" in host or host.startswith(".") for host in ALLOWED_HOSTS):
    raise ImproperlyConfigured("Set PHARMASAFE_ALLOWED_HOSTS to explicit hostnames.")

SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = int(os.environ.get("PHARMASAFE_HSTS_SECONDS", "31536000"))
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
