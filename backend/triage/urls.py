from .accounts import ChangePassword, DeleteAccount, Login, Logout, Register
from .diagnostics import CrashReport
from django.urls import path

from .views import (
    FusionAnalyzeView,
    HealthView,
    readiness,
    Mode1CatalogView,
    Mode1TriageView,
    Mode2AnalyzeView,
    Mode3AnalyzeView,
)

urlpatterns = [
    path("auth/register/", Register.as_view()),
    path("auth/login/", Login.as_view()),
    path("auth/logout/", Logout.as_view()),
    path("auth/delete/", DeleteAccount.as_view()),
    path("auth/change-password/", ChangePassword.as_view()),
    path("diagnostics/", CrashReport.as_view()),
    path("health/", HealthView.as_view(), name="api-health"),
    path("ready/", readiness, name="api-readiness"),
    path("mode1/catalog/", Mode1CatalogView.as_view(), name="mode1-catalog"),
    path("mode1/triage/", Mode1TriageView.as_view(), name="mode1-triage"),
    path("mode2/analyze/", Mode2AnalyzeView.as_view(), name="mode2-analyze"),
    path("mode3/analyze/", Mode3AnalyzeView.as_view(), name="mode3-analyze"),
    path("fusion/analyze/", FusionAnalyzeView.as_view(), name="fusion-analyze"),
]
