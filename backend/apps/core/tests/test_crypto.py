import pytest
from cryptography.fernet import Fernet
from django.core.exceptions import ImproperlyConfigured
from django.db import connection

from apps.core.crypto import DecryptionError, decrypt, encrypt
from apps.core.tenancy import tenant_context
from tests.testapp.models import Widget


def test_round_trip():
    assert decrypt(encrypt("daraja-consumer-secret")) == "daraja-consumer-secret"


def test_ciphertext_does_not_contain_plaintext_and_differs_each_time():
    first, second = encrypt("s3cret"), encrypt("s3cret")
    assert "s3cret" not in first
    assert first != second


def test_tampered_value_is_rejected():
    token = encrypt("s3cret")
    tampered = token[:-4] + ("AAAA" if not token.endswith("AAAA") else "BBBB")
    with pytest.raises(DecryptionError):
        decrypt(tampered)


def test_key_rotation_old_values_still_readable(settings):
    old_key = settings.FIELD_ENCRYPTION_KEYS[0]
    token_with_old_key = encrypt("s3cret")

    settings.FIELD_ENCRYPTION_KEYS = [Fernet.generate_key().decode(), old_key]

    assert decrypt(token_with_old_key) == "s3cret"


def test_value_from_an_unknown_key_is_rejected(settings):
    token = encrypt("s3cret")
    settings.FIELD_ENCRYPTION_KEYS = [Fernet.generate_key().decode()]
    with pytest.raises(DecryptionError):
        decrypt(token)


def test_missing_keys_fail_loudly(settings):
    settings.FIELD_ENCRYPTION_KEYS = []
    with pytest.raises(ImproperlyConfigured):
        encrypt("s3cret")


@pytest.mark.django_db
def test_encrypted_field_stores_ciphertext_and_reads_plaintext(tenant_a):
    with tenant_context(tenant_a):
        widget = Widget.objects.create(name="router", secret="radius-shared-secret")
        with connection.cursor() as cursor:
            cursor.execute("SELECT secret FROM testapp_widget WHERE id = %s", [widget.pk])
            (stored,) = cursor.fetchone()
        reloaded = Widget.objects.get(pk=widget.pk)

    assert "radius-shared-secret" not in stored
    assert reloaded.secret == "radius-shared-secret"


@pytest.mark.django_db
def test_encrypted_field_allows_null(tenant_a):
    with tenant_context(tenant_a):
        widget = Widget.objects.create(name="router", secret=None)
        assert Widget.objects.get(pk=widget.pk).secret is None
