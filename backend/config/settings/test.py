"""Settings for the automated test suite (locally and in CI)."""

import os

# Tests need no real secret; set a throwaway one before base settings read it.
os.environ.setdefault("DJANGO_SECRET_KEY", "test-only-not-secret")

from .base import *  # noqa: E402, F403

DEBUG = False

# Fast hashing keeps tests quick; real hashing is configured in base/prod.
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True

LOGGING["root"]["level"] = "WARNING"  # noqa: F405
