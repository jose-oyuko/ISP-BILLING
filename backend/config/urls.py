from django.conf import settings
from django.urls import include, path

from config.views import health

urlpatterns = [
    path("health", health, name="health"),
    path("api/v1/", include("config.api_urls")),
]

if settings.DEBUG:  # the committed openapi.yaml is the contract; this is for browsing it
    from drf_spectacular.views import SpectacularAPIView

    urlpatterns.append(path("api/schema/", SpectacularAPIView.as_view(), name="api-schema"))
