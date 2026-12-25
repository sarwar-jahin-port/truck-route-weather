from django.urls import path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from planner.api.views import HealthView, PlacesView, PlanTripView

urlpatterns = [
    path("health", HealthView.as_view(), name="health"),
    path("places", PlacesView.as_view(), name="places"),
    path("trips/plan", PlanTripView.as_view(), name="plan-trip"),
    path("schema", SpectacularAPIView.as_view(), name="schema"),
    path("docs", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
]
