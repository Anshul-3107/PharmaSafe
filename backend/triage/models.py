import uuid

from django.conf import settings
from django.db import models


class MobileSession(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    account_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    digest = models.CharField(max_length=64, unique=True, null=True)
    expires_at = models.DateTimeField()
    password_stamp = models.CharField(max_length=64)
