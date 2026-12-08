"""Read settings from environment variables.

Settings come only from the environment (never from values committed to git), so the same
code runs locally, in CI and in production with different configuration.
"""

import base64
import hashlib
import os

from django.core.exceptions import ImproperlyConfigured

_REQUIRED = object()


def env(name: str, default: str | object = _REQUIRED) -> str:
    """Return an environment variable, or fail loudly if a required one is missing."""
    value = os.environ.get(name)
    if value is None or value == "":
        if default is _REQUIRED:
            raise ImproperlyConfigured(f"Missing required environment variable: {name}")
        return default  # type: ignore[return-value]
    return value


def env_bool(name: str, default: bool = False) -> bool:
    value = os.environ.get(name)
    if value is None or value == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def env_list(name: str, default: str = "") -> list[str]:
    """Comma-separated list, e.g. ALLOWED_HOSTS=example.com,www.example.com"""
    raw = os.environ.get(name, default)
    return [item.strip() for item in raw.split(",") if item.strip()]


def derive_dev_encryption_key(secret_key: str) -> str:
    """A stable encryption key for development and tests only, derived from SECRET_KEY.

    Production must set FIELD_ENCRYPTION_KEYS explicitly (enforced in settings/prod.py).
    """
    digest = hashlib.sha256(("field-encryption:" + secret_key).encode()).digest()
    return base64.urlsafe_b64encode(digest).decode()
