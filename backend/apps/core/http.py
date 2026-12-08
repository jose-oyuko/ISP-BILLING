"""HTTP helpers."""

from django.conf import settings
from django.http import HttpRequest


def client_ip(request: HttpRequest) -> str:
    """The real client IP, taking trusted proxies into account (settings.NUM_PROXIES).

    With N trusted proxies in front of Django (e.g. Caddy), the client is the N-th address
    from the right in X-Forwarded-For; anything further left was supplied by the client and
    can't be trusted. Must match how DRF's rate limiting identifies clients.
    """
    remote = request.META.get("REMOTE_ADDR", "")
    proxies = settings.NUM_PROXIES
    if proxies <= 0:
        return remote
    forwarded = [part.strip() for part in request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")]
    forwarded = [part for part in forwarded if part]
    if not forwarded:
        return remote
    return forwarded[-min(proxies, len(forwarded))]
