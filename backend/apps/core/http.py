"""HTTP helpers."""

import ipaddress

from django.conf import settings
from django.http import HttpRequest


def client_ip(request: HttpRequest) -> str:
    """The real client IP, taking trusted proxies into account (settings.NUM_PROXIES).

    With N trusted proxies in front of Django (e.g. Caddy), the client is the N-th address
    from the right in X-Forwarded-For; anything further left was supplied by the client and
    can't be trusted. Must match how DRF's rate limiting identifies clients.
    """
    remote = _valid_ip(request.META.get("REMOTE_ADDR", ""))
    proxies = settings.NUM_PROXIES
    if proxies <= 0:
        return remote
    forwarded = [part.strip() for part in request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")]
    forwarded = [part for part in forwarded if part]
    if not forwarded:
        return remote
    # A misconfigured proxy count could hand us client-written junk: never pass that on.
    return _valid_ip(forwarded[-min(proxies, len(forwarded))]) or remote


def _valid_ip(value: str) -> str:
    try:
        return str(ipaddress.ip_address(value))
    except ValueError:
        return ""
