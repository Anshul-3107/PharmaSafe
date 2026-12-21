"""Railway's HTTPS edge and private PostgreSQL service, isolated from local development."""
from ipaddress import ip_address
from urllib.parse import unquote, urlsplit

from django.core.exceptions import ImproperlyConfigured
from django.http import HttpResponse

PROBE_HOST = "healthcheck.railway.app"
READY_PATH = "/api/v1/ready/"


def database_config(value):
    # Only Railway's private PostgreSQL reference. Never pass arbitrary URL options
    # to libpq or fall back to a disposable SQLite file.
    try:
        url = urlsplit(value)
        name = unquote(url.path.removeprefix("/"))
        if (url.scheme not in {"postgres", "postgresql"} or not url.hostname
                or not url.hostname.endswith(".railway.internal")
                or not url.username or not url.password or not name or "/" in name
                or url.query or url.fragment or url.port == 0):
            raise ValueError
        return {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": name, "HOST": url.hostname, "PORT": url.port or 5432,
            "USER": unquote(url.username), "PASSWORD": unquote(url.password),
            "CONN_MAX_AGE": 60, "CONN_HEALTH_CHECKS": True,
            "OPTIONS": {"connect_timeout": 5, "sslmode": "require"},
        }
    except ValueError:
        raise ImproperlyConfigured("Set DATABASE_URL to the private Railway Postgres URL.") from None


class RailwayEdge:
    """Only expose the probe on Railway's special hostname. DRF uses REMOTE_ADDR."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        host = request.get_host().split(":")[0].lower().rstrip(".")
        if host == PROBE_HOST and request.path_info != READY_PATH:
            return HttpResponse(status=404)
        # Railway sets X-Real-IP. Never trust a client-supplied X-Forwarded-For list.
        if request.is_secure() and "HTTP_X_REAL_IP" in request.META:
            try:
                request.META["REMOTE_ADDR"] = str(ip_address(request.META["HTTP_X_REAL_IP"]))
            except ValueError:
                return HttpResponse(status=400)
        return self.get_response(request)
