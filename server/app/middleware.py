from django.http import JsonResponse

from app.services import requires_email_verification

# Requests to these paths are still served for unverified users, otherwise
# they could never reach the endpoints that complete or undo verification.
UNVERIFIED_EMAIL_ALLOWED_PATHS = {
    "/app/login/",
    "/app/signup/",
    "/app/logout/",
    "/app/verify-email/",
    "/app/resend-email-pin/",
    "/app/user",
}


def email_verification_middleware(get_response):
    def middleware(request):
        if request.path.startswith(("/app/", "/billing/")) and request.path not in UNVERIFIED_EMAIL_ALLOWED_PATHS:
            user_id = request.session.get("user_id")

            if user_id and requires_email_verification(user_id):
                return JsonResponse(
                    {"error": "Email verification required", "email_verified": False},
                    status=403,
                )

        return get_response(request)

    return middleware
