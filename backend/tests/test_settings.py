"""Production settings must refuse to start when misconfigured.

Each case imports the settings in a fresh Python process with a controlled environment,
so one case cannot leak into another.
"""

import os
import subprocess
import sys
from pathlib import Path

from cryptography.fernet import Fernet

BACKEND_DIR = Path(__file__).resolve().parent.parent
GOOD_KEY = "k" * 64

BASE_ENV = {
    "DB_NAME": "x",
    "DB_USER": "x",
    "DB_PASSWORD": "x",
    "DJANGO_ALLOWED_HOSTS": "billing.example.com",
    "FRONTEND_URL": "https://billing.example.com",
    "NUM_PROXIES": "1",
    "FIELD_ENCRYPTION_KEYS": Fernet.generate_key().decode(),
}


def _import_prod_settings(extra_env: dict[str, str], drop: tuple[str, ...] = ()):
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(("DJANGO_", "DB_", "FIELD_", "NUM_PROXIES", "FRONTEND_URL"))
    }
    env.update(BASE_ENV)
    env.update(extra_env)
    for key in drop:
        env.pop(key, None)
    return subprocess.run(
        [sys.executable, "-c", "import config.settings.prod"],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def test_prod_starts_with_valid_configuration():
    result = _import_prod_settings({"DJANGO_SECRET_KEY": GOOD_KEY})
    assert result.returncode == 0, result.stderr


def test_prod_refuses_missing_secret_key():
    result = _import_prod_settings({})
    assert result.returncode != 0
    assert "DJANGO_SECRET_KEY" in result.stderr


def test_prod_refuses_development_secret_key():
    result = _import_prod_settings({"DJANGO_SECRET_KEY": "dev-insecure-" + "x" * 60})
    assert result.returncode != 0
    assert "development value" in result.stderr


def test_prod_refuses_short_secret_key():
    result = _import_prod_settings({"DJANGO_SECRET_KEY": "short"})
    assert result.returncode != 0


def test_prod_refuses_missing_allowed_hosts():
    result = _import_prod_settings({"DJANGO_SECRET_KEY": GOOD_KEY}, drop=("DJANGO_ALLOWED_HOSTS",))
    assert result.returncode != 0
    assert "DJANGO_ALLOWED_HOSTS" in result.stderr


def test_prod_refuses_missing_database_password():
    result = _import_prod_settings({"DJANGO_SECRET_KEY": GOOD_KEY}, drop=("DB_PASSWORD",))
    assert result.returncode != 0
    assert "DB_PASSWORD" in result.stderr


def test_prod_has_https_protections():
    code = (
        "import config.settings.prod as s;"
        "assert s.DEBUG is False;"
        "assert s.SECURE_SSL_REDIRECT and s.SESSION_COOKIE_SECURE and s.CSRF_COOKIE_SECURE;"
        "assert s.SECURE_HSTS_SECONDS >= 31536000"
    )
    env = {k: v for k, v in os.environ.items() if not k.startswith(("DJANGO_", "DB_"))}
    env.update(BASE_ENV)
    env["DJANGO_SECRET_KEY"] = GOOD_KEY
    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr


def test_prod_refuses_missing_encryption_keys():
    result = _import_prod_settings({"DJANGO_SECRET_KEY": GOOD_KEY}, drop=("FIELD_ENCRYPTION_KEYS",))
    assert result.returncode != 0
    assert "FIELD_ENCRYPTION_KEYS must be set" in result.stderr


def test_prod_refuses_invalid_encryption_key():
    result = _import_prod_settings(
        {"DJANGO_SECRET_KEY": GOOD_KEY, "FIELD_ENCRYPTION_KEYS": "not-a-fernet-key"}
    )
    assert result.returncode != 0
    assert "invalid key" in result.stderr


def test_prod_refuses_missing_proxy_count():
    result = _import_prod_settings({"DJANGO_SECRET_KEY": GOOD_KEY}, drop=("NUM_PROXIES",))
    assert result.returncode != 0
    assert "NUM_PROXIES" in result.stderr
