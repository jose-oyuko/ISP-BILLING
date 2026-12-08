"""Local development on the owner's machine (Docker Compose)."""

from config.env import derive_dev_encryption_key

from .base import *  # noqa: F403
from .base import FIELD_ENCRYPTION_KEYS, SECRET_KEY

DEBUG = True

if not FIELD_ENCRYPTION_KEYS:
    FIELD_ENCRYPTION_KEYS = [derive_dev_encryption_key(SECRET_KEY)]
