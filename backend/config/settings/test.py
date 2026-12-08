"""Settings for the automated test suite (locally and in CI)."""

import os

# Tests need no real secret; set a throwaway one before base settings read it.
os.environ.setdefault("DJANGO_SECRET_KEY", "test-only-not-secret")

from config.env import derive_dev_encryption_key  # noqa: E402

from .base import *  # noqa: E402, F403
from .base import FIELD_ENCRYPTION_KEYS, INSTALLED_APPS, SECRET_KEY  # noqa: E402

# A test-only app with tenant-owned models (tests/testapp).
INSTALLED_APPS = [*INSTALLED_APPS, "tests.testapp"]

if not FIELD_ENCRYPTION_KEYS:
    FIELD_ENCRYPTION_KEYS = [derive_dev_encryption_key(SECRET_KEY)]

DEBUG = False

# Fast hashing keeps tests quick; real hashing is configured in base/prod.
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"

CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True

LOGGING["root"]["level"] = "WARNING"  # noqa: F405
