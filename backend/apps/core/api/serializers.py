from rest_framework import serializers

from apps.core.models import PlatformSettings


class ErrorDetailSerializer(serializers.Serializer):
    code = serializers.CharField()
    message = serializers.CharField()
    fields = serializers.DictField(child=serializers.ListField(child=serializers.CharField()))


class ErrorSerializer(serializers.Serializer):
    """The one error shape of the API (D-023). For the OpenAPI schema."""

    error = ErrorDetailSerializer()


class BrandingSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlatformSettings
        fields = ["product_name"]
