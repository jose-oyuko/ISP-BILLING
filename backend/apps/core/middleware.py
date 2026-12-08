import re
import uuid

from apps.core import context
from apps.core.context import current_tenant_id, request_id, rls_bypass
from apps.core.http import client_ip

# Accept a caller's request ID (e.g. from a load balancer) only if it looks harmless.
_VALID_REQUEST_ID = re.compile(r"[A-Za-z0-9._-]{1,64}")  # used with fullmatch


class RequestContextMiddleware:
    """Starts every request with a clean context and a request ID.

    - The request ID appears in every log line and in the `X-Request-ID` response header, so a
      problem a user reports can be traced through the logs.
    - The client's IP and user agent are kept for the audit log.
    - The tenant context always starts empty and is always cleared afterwards, even if the view
      fails, so one request can never inherit another's tenant. (Which tenant a request belongs
      to is decided after login, from phase 0.3.)
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        incoming = request.headers.get("X-Request-ID", "")
        rid = incoming if _VALID_REQUEST_ID.fullmatch(incoming) else uuid.uuid4().hex
        request.request_id = rid

        tokens = (
            (request_id, request_id.set(rid)),
            (current_tenant_id, current_tenant_id.set(None)),
            (rls_bypass, rls_bypass.set(False)),
            (context.client_ip, context.client_ip.set(client_ip(request) or None)),
            (context.user_agent, context.user_agent.set(request.headers.get("User-Agent", ""))),
        )
        try:
            response = self.get_response(request)
        finally:
            for var, token in reversed(tokens):
                var.reset(token)

        response["X-Request-ID"] = rid
        return response
