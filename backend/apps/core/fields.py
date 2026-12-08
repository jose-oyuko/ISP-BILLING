from django.db import models

from apps.core.crypto import decrypt, encrypt


class EncryptedTextField(models.TextField):
    """Text stored encrypted in the database, plain in Python.

    The stored value changes every time it is saved (random nonce), so you cannot filter,
    search, sort or put a unique constraint on this field. Use it only for secrets.
    """

    def from_db_value(self, value, expression, connection):
        if value is None:
            return None
        return decrypt(value)

    def get_prep_value(self, value):
        value = super().get_prep_value(value)
        if value is None:
            return None
        return encrypt(value)
