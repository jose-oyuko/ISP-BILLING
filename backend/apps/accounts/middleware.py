from django.contrib.auth import logout

from apps.accounts import two_factor
from apps.accounts.services import SESSION_TENANT_KEY, get_active_membership, session_trusted
from apps.core.tenancy import tenant_context


class TenantMiddleware:
    """Runs each logged-in request as the ISP selected in the user's session.

    The membership is re-checked on every request, so removing someone from an ISP, or
    suspending the ISP, takes effect immediately. A tampered or stale session value simply
    gives no tenant (and tenant endpoints then refuse the request).

    Must come after AuthenticationMiddleware.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.membership = None
        # Owners, admins and platform staff without two-factor login may only set it up
        # (enforced by the API permissions, D-067).
        request.two_factor_setup_required = False
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated:
            since = two_factor.enabled_since(user)
            if not session_trusted(request, since):
                # Logged in with only a password before 2FA was switched on (or set up again):
                # end the session, so the second factor is asked for (D-067).
                logout(request)
                return self.get_response(request)
            tenant_id = request.session.get(SESSION_TENANT_KEY)
            if tenant_id:
                request.membership = get_active_membership(user, tenant_id)
            request.two_factor_setup_required = two_factor.setup_required(
                user, request.membership, enabled=since is not None
            )

        if request.membership is None:
            return self.get_response(request)
        with tenant_context(request.membership.tenant_id):
            return self.get_response(request)
