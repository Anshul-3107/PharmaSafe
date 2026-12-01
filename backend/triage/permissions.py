"""
Optional constant-time API key authentication permission for PharmaSafe API.
When `settings.PHARMASAFE_API_KEY` is non-empty, requests must supply a matching
`X-API-Key` HTTP header. When unset in local dev, access remains open.
"""

from __future__ import annotations

import hmac

from django.conf import settings
from rest_framework.permissions import BasePermission


class OptionalAPIKeyPermission(BasePermission):
    message = "Valid X-API-Key header required."

    def has_permission(self, request, view) -> bool:
        expected = getattr(settings, "PHARMASAFE_API_KEY", "") or ""
        if not expected:
            return True
        provided = request.headers.get("X-API-Key", "")
        if not provided:
            return False
        return hmac.compare_digest(provided.encode("utf-8"), expected.encode("utf-8"))
