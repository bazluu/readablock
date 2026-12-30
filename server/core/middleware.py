from django.http import JsonResponse
from django.middleware.csrf import get_token
from ninja.utils import check_csrf

# Endpoints reachable before any API response has set a csrftoken cookie (a
# fresh browser's very first POSTs, which cannot carry the token yet). They
# still receive the cookie in their own response, so every request after
# them is protected.
PRE_AUTH_PATHS = {
    "/app/login/",
    "/app/signup/",
    "/app/verify-email/",
    "/app/resend-email-pin/",
}

# Authenticated by HMAC signature instead of session cookie, so no CSRF
# token applies. Covers the per-category webhook endpoints.
SIGNATURE_AUTH_PREFIXES = (
    "/billing/webhook",
)


def api_csrf_middleware(get_response):
    """
    Ninja marks all its views exempt from Django's CSRF middleware, which
    leaves the session-cookie APIs unprotected against cross-site POSTs. For
    API paths this middleware restores standard Django CSRF behaviour: every
    response carries a csrftoken cookie, and unsafe methods must echo its
    value as the X-CSRFToken header.
    """

    def process_view(request, view_func, view_args, view_kwargs):
        if request.method not in ("POST", "PUT", "PATCH", "DELETE"):
            return None
        if request.path in PRE_AUTH_PATHS or request.path.startswith(SIGNATURE_AUTH_PREFIXES):
            return None
        error_response = check_csrf(request)
        if error_response:
            return JsonResponse({"error": "CSRF check failed"}, status=403)
        return None

    def middleware(request):
        if request.path.startswith(("/app/", "/billing/")):
            get_token(request)
        return get_response(request)

    middleware.process_view = process_view
    return middleware
