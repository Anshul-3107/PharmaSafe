from django.urls import path

from .views import (
    FusionAnalyzeView,
    HealthView,
    Mode1CatalogView,
    Mode1TriageView,
    Mode2AnalyzeView,
    Mode3AnalyzeView,
)

urlpatterns = [
    path("health/", HealthView.as_view(), name="api-health"),
    path("mode1/catalog/", Mode1CatalogView.as_view(), name="mode1-catalog"),
    path("mode1/triage/", Mode1TriageView.as_view(), name="mode1-triage"),
    path("mode2/analyze/", Mode2AnalyzeView.as_view(), name="mode2-analyze"),
    path("mode3/analyze/", Mode3AnalyzeView.as_view(), name="mode3-analyze"),
    path("fusion/analyze/", FusionAnalyzeView.as_view(), name="fusion-analyze"),
]
