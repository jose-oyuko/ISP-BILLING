from django.urls import include, path

from config.views import health

urlpatterns = [
    path("health", health, name="health"),
    path("api/v1/", include("config.api_urls")),
]
