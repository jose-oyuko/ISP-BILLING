from django.core.validators import RegexValidator
from django.db import models

from apps.core.models import BaseModel

kra_pin_validator = RegexValidator(
    regex=r"^[AP][0-9]{9}[A-Z]$",
    message="Enter a valid KRA PIN, like P051234567X.",
    code="invalid_kra_pin",
)


class Tenant(BaseModel):
    """One ISP using the platform (decision D-001).

    This is a platform-level table: it is not tenant-scoped itself.
    """

    class Status(models.TextChoices):
        TRIAL = "trial", "Trial"
        ACTIVE = "active", "Active"
        SUSPENDED = "suspended", "Suspended"

    class LicenceCategory(models.TextChoices):
        """Communications Authority of Kenya licence categories relevant to ISPs."""

        NFP_TIER_1 = "nfp_tier_1", "Network Facilities Provider, Tier 1"
        NFP_TIER_2 = "nfp_tier_2", "Network Facilities Provider, Tier 2"
        NFP_TIER_3 = "nfp_tier_3", "Network Facilities Provider, Tier 3"
        ASP = "asp", "Applications Service Provider"
        OTHER = "other", "Other"

    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=60, unique=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.TRIAL)

    kra_pin = models.CharField("KRA PIN", max_length=11, blank=True, validators=[kra_pin_validator])
    ca_licence_category = models.CharField(
        "CA licence category", max_length=20, choices=LicenceCategory.choices, blank=True
    )
    ca_licence_number = models.CharField("CA licence number", max_length=60, blank=True)
    support_phone = models.CharField(max_length=12, blank=True)  # stored as 2547XXXXXXXX
    support_email = models.EmailField(blank=True)
    address = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs) -> None:
        self.kra_pin = self.kra_pin.strip().upper()
        super().save(*args, **kwargs)

    @property
    def is_suspended(self) -> bool:
        return self.status == self.Status.SUSPENDED
