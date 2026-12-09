from drf_spectacular.utils import extend_schema
from rest_framework.permissions import SAFE_METHODS, AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core import branding
from apps.core.api.permissions import IsPlatformStaff
from apps.core.api.serializers import BrandingSerializer, ErrorSerializer


class BrandingView(APIView):
    """The product name. Anyone may read it (the login page needs it); only platform staff
    may change it."""

    serializer_class = BrandingSerializer

    def get_permissions(self):
        return [AllowAny()] if self.request.method in SAFE_METHODS else [IsPlatformStaff()]

    @extend_schema(responses=BrandingSerializer)
    def get(self, request):
        return Response(BrandingSerializer(branding.get_settings()).data)

    @extend_schema(
        request=BrandingSerializer,
        responses={200: BrandingSerializer, 400: ErrorSerializer, 403: ErrorSerializer},
    )
    def patch(self, request):
        data = BrandingSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        settings = branding.update_product_name(data.validated_data["product_name"], request.user)
        return Response(BrandingSerializer(settings).data)
