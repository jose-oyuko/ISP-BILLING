from django.urls import path

from config.urls import urlpatterns as project_urlpatterns
from tests.testapp.views import ErrorView, LoginRequiredView

urlpatterns = [
    *project_urlpatterns,
    path("test/errors/<str:kind>", ErrorView.as_view()),
    path("test/login-required", LoginRequiredView.as_view()),
]
