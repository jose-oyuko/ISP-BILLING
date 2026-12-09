"""The product's name, shown on the login page, in the dashboard and in emails (D-064).

Only platform staff may change it, and every change is audited (via core.events).
"""

from django.db import transaction

from apps.core import events
from apps.core.models import PlatformSettings


def get_settings() -> PlatformSettings:
    """Read-only: the row is created by migration core 0002. Falls back to the defaults."""
    return PlatformSettings.objects.filter(pk=1).first() or PlatformSettings()


def product_name() -> str:
    return get_settings().product_name


@transaction.atomic
def update_product_name(name: str, actor) -> PlatformSettings:
    settings = PlatformSettings.objects.select_for_update().get_or_create(pk=1)[0]
    before = settings.product_name
    settings.product_name = name.strip()
    settings.full_clean()
    settings.save()
    if settings.product_name != before:
        events.platform_settings_changed.send(
            sender=PlatformSettings,
            actor=actor,
            before={"product_name": before},
            after={"product_name": settings.product_name},
        )
    return settings
