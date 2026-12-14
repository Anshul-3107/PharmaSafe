import hashlib
import hmac
import re

from django.utils import timezone
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed

from .models import MobileSession


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


class MobileAuthentication(BaseAuthentication):
    def authenticate_header(self, request):
        return "Bearer"

    def authenticate(self, request):
        header = get_authorization_header(request)
        if not header:
            return None
        match = re.fullmatch(rb"Bearer ([a-fA-F0-9]{64})", header, re.I)
        if match:
            session = MobileSession.objects.select_related("user").filter(
                digest=digest(match[1].decode()), expires_at__gt=timezone.now(),
                user__is_active=True,
            ).first()
            if session and hmac.compare_digest(session.password_stamp, digest(session.user.password)):
                return session.user, session
        raise AuthenticationFailed("Sign in again to continue.")
