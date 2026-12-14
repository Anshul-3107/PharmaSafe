"""Root URL configuration for PharmaSafe API."""

from django.conf import settings
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("api/v1/", include("triage.urls")),
]

if settings.ENVIRONMENT == "development":
    urlpatterns.append(path("admin/", admin.site.urls))
