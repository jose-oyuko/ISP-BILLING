import pytest
from django.core.exceptions import ImproperlyConfigured

from config.env import env, env_bool, env_list


def test_env_returns_value(monkeypatch):
    monkeypatch.setenv("SAMPLE", "value")
    assert env("SAMPLE") == "value"


def test_env_required_missing_raises(monkeypatch):
    monkeypatch.delenv("SAMPLE", raising=False)
    with pytest.raises(ImproperlyConfigured, match="SAMPLE"):
        env("SAMPLE")


def test_env_empty_counts_as_missing(monkeypatch):
    monkeypatch.setenv("SAMPLE", "")
    assert env("SAMPLE", default="fallback") == "fallback"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("true", True), ("1", True), ("YES", True), ("on", True), ("false", False), ("0", False)],
)
def test_env_bool(monkeypatch, raw, expected):
    monkeypatch.setenv("FLAG", raw)
    assert env_bool("FLAG") is expected


def test_env_bool_default(monkeypatch):
    monkeypatch.delenv("FLAG", raising=False)
    assert env_bool("FLAG", default=True) is True


def test_env_list_trims_and_skips_blanks(monkeypatch):
    monkeypatch.setenv("HOSTS", " a.example.com, ,b.example.com ")
    assert env_list("HOSTS") == ["a.example.com", "b.example.com"]
