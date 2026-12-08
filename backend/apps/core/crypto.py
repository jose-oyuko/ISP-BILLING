"""Encryption for secrets stored in the database (tenant M-Pesa keys, RADIUS secrets, ...).

Uses Fernet (AES with an integrity check) from the `cryptography` library. Keys come from the
FIELD_ENCRYPTION_KEYS setting: a list where the first key encrypts and every key can decrypt,
so keys can be rotated by putting a new key first and re-saving old rows.
"""

from cryptography.fernet import Fernet, InvalidToken, MultiFernet
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured


class DecryptionError(Exception):
    """The stored value can't be decrypted: wrong key, or the data was altered."""


def _fernet() -> MultiFernet:
    keys = settings.FIELD_ENCRYPTION_KEYS
    if not keys:
        raise ImproperlyConfigured("FIELD_ENCRYPTION_KEYS is not set.")
    return MultiFernet([Fernet(key) for key in keys])


def encrypt(plaintext: str) -> str:
    return _fernet().encrypt(plaintext.encode()).decode()


def decrypt(token: str) -> str:
    try:
        return _fernet().decrypt(token.encode()).decode()
    except InvalidToken as exc:
        raise DecryptionError("Stored secret could not be decrypted.") from exc
