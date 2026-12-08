"""Brute-force protection for logins, shared by every login path (see backends.py).

Two counters, each over a 15-minute window, and each counted BEFORE the password is checked
(so parallel requests can't slip past):

- per email + client IP: 5 attempts. Stops guessing from one place, without letting an
  attacker lock the real user out from everywhere else.
- per email, any IP: 50 attempts. Stops guessing spread over many IPs.

A successful login clears both counters for that email and IP. Counters apply equally to
emails that don't exist, so responses never reveal whether an account exists. Emails are
hashed in cache keys.
"""

import hashlib

from django.core.cache import cache

WINDOW_SECONDS = 15 * 60
MAX_PER_EMAIL_AND_IP = 5
MAX_PER_EMAIL = 50


def _digest(email: str) -> str:
    return hashlib.sha256(email.strip().lower().encode()).hexdigest()


def _pair_key(email: str, ip: str) -> str:
    return f"login-attempts:{_digest(email)}:{ip}"


def _email_key(email: str) -> str:
    return f"login-attempts:{_digest(email)}"


def _increment(key: str) -> int:
    cache.add(key, 0, timeout=WINDOW_SECONDS)  # starts the window on the first attempt
    try:
        return cache.incr(key)
    except ValueError:  # expired between add and incr
        cache.set(key, 1, timeout=WINDOW_SECONDS)
        return 1


def register_attempt(email: str, ip: str) -> bool:
    """Count a login attempt. Returns False if this attempt must be refused (locked)."""
    per_pair = _increment(_pair_key(email, ip))
    per_email = _increment(_email_key(email))
    return per_pair <= MAX_PER_EMAIL_AND_IP and per_email <= MAX_PER_EMAIL


def is_locked(email: str, ip: str) -> bool:
    return (
        cache.get(_pair_key(email, ip), 0) >= MAX_PER_EMAIL_AND_IP
        or cache.get(_email_key(email), 0) >= MAX_PER_EMAIL
    )


def clear(email: str, ip: str | None = None) -> None:
    """After a successful login (email + IP) or a password reset (email-wide counter)."""
    cache.delete(_email_key(email))
    if ip is not None:
        cache.delete(_pair_key(email, ip))
