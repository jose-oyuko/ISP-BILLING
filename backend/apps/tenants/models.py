from django.db import models

from apps.core.models import BaseModel


class Tenant(BaseModel):
    """One ISP using the platform (decision D-001).

    This is a platform-level table: it is not tenant-scoped itself. Phase 0.2 keeps it minimal
    so tenant-owned tables have something to point to; phase 0.3 adds business details.
    """

    class Status(models.TextChoices):
        TRIAL = "trial", "Trial"
        ACTIVE = "active", "Active"
        SUSPENDED = "suspended", "Suspended"

    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=60, unique=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.TRIAL)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name
