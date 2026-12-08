from django.contrib.auth.backends import ModelBackend

from apps.accounts import lockout
from apps.core.http import client_ip


class LockoutModelBackend(ModelBackend):
    """Django's email/password check plus brute-force lockout.

    Lives in the authentication backend so EVERY login path (API, any future admin or form)
    is protected, not just one view. When an attempt is refused for lockout, it sets
    `request.login_locked = True` so the API can explain why.
    """

    def authenticate(self, request, username=None, password=None, **kwargs):
        if request is None or username is None:
            return None  # every login path must pass the request, so lockout can apply
        ip = client_ip(request)
        if not lockout.register_attempt(username, ip):
            request.login_locked = True
            return None
        user = super().authenticate(request, username=username, password=password, **kwargs)
        if user is not None:
            lockout.clear(username, ip)
        return user
