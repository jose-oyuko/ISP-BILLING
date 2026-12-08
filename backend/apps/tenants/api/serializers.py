from rest_framework import serializers

from apps.core.phones import InvalidPhoneNumber, normalize_phone
from apps.tenants import services
from apps.tenants.models import Tenant


class TenantSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tenant
        fields = [
            "id",
            "name",
            "slug",
            "status",
            "kra_pin",
            "ca_licence_category",
            "ca_licence_number",
            "support_phone",
            "support_email",
            "address",
        ]
        # The ISP can't change its own address on the platform or its account status.
        read_only_fields = ["id", "slug", "status"]

    def to_internal_value(self, data):
        # Uppercase before the format check runs, so "p051234567x" is accepted.
        if isinstance(data.get("kra_pin"), str):
            data = data.copy()
            data["kra_pin"] = data["kra_pin"].strip().upper()
        return super().to_internal_value(data)

    def validate_support_phone(self, value: str) -> str:
        if not value:
            return value
        try:
            return normalize_phone(value)
        except InvalidPhoneNumber as exc:
            raise serializers.ValidationError(exc.message) from None

    def update(self, instance: Tenant, validated_data: dict) -> Tenant:
        # Through the service, so the change is audited in the same transaction.
        return services.update_profile(instance, validated_data, actor=self.context["request"].user)
