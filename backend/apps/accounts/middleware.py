from apps.accounts.services import SESSION_TENANT_KEY, get_active_membership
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
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated:
            tenant_id = request.session.get(SESSION_TENANT_KEY)
            if tenant_id:
                request.membership = get_active_membership(user, tenant_id)

        if request.membership is None:
            return self.get_response(request)
        with tenant_context(request.membership.tenant_id):
            return self.get_response(request)
