import re

from django.conf import settings
from django.contrib.auth.models import User

from ninja import NinjaAPI, Schema
from ninja.responses import Response

from billing import models, services

api = NinjaAPI(urls_namespace="billing")

# Paystack references are alphanumeric with dashes/underscores; rejecting
# everything else keeps user input out of the verify URL path.
REFERENCE_PATTERN = re.compile(r"[A-Za-z0-9_-]{1,100}")


def get_user_id(request):
    return request.session.get("user_id")


class CheckoutSchema(Schema):
    plan_code: str


@api.get("/status")
def billing_status(request):
    user_id = get_user_id(request)
    if user_id is None:
        return Response({"error": "Authentication required"}, status=401)

    subscribed = models.Subscription.objects.filter(
        user_id=user_id, status="active"
    ).exists()

    return Response(
        {"entitled": services.is_entitled(user_id), "subscribed": subscribed}, status=200
    )


@api.post("/checkout")
def checkout(request, data: CheckoutSchema):
    user_id = get_user_id(request)
    if user_id is None:
        return Response({"error": "Authentication required"}, status=401)

    plan = models.Plan.objects.filter(code=data.plan_code, is_active=True).first()
    if plan is None:
        return Response({"error": "Unknown plan"}, status=404)

    user = User.objects.filter(id=user_id).first()
    if user is None:
        return Response({"error": "Authentication required"}, status=401)

    try:
        transaction = services.initialize_checkout(
            user.email,
            plan.code,
            callback_url=settings.PAYSTACK_CALLBACK_URL,
        )
    except services.PaystackError as error:
        return Response({"error": str(error)}, status=502)

    return Response(
        {
            "authorization_url": transaction["authorization_url"],
            "reference": transaction["reference"],
        },
        status=200,
    )


@api.get("/verify")
def verify(request, reference: str):
    user_id = get_user_id(request)
    if user_id is None:
        return Response({"error": "Authentication required"}, status=401)

    if not REFERENCE_PATTERN.fullmatch(reference):
        return Response({"error": "Invalid reference"}, status=400)

    user = User.objects.filter(id=user_id).first()
    if user is None:
        return Response({"error": "Authentication required"}, status=401)

    try:
        result = services.confirm_payment(reference, user)
    except services.PaymentOwnershipError:
        return Response({"error": "This payment does not belong to your account"}, status=403)
    except services.PaystackError as error:
        return Response({"error": str(error)}, status=502)

    return Response({"entitled": services.is_entitled(user_id), **result}, status=200)


@api.get("/subscription")
def subscription(request):
    user_id = get_user_id(request)
    if user_id is None:
        return Response({"error": "Authentication required"}, status=401)

    subscription = (
        models.Subscription.objects.filter(user_id=user_id)
        .select_related("plan")
        .order_by("-created_at")
        .first()
    )
    if subscription is None:
        return Response({"subscribed": False, "subscription": None}, status=200)

    return Response(
        {
            "entitled": services.is_entitled(user_id),
            "subscribed": subscription.status == "active",
            "subscription": {
                "plan": subscription.plan.name,
                "amount": subscription.plan.amount,
                "currency": subscription.plan.currency,
                "interval": subscription.plan.interval,
                "status": subscription.status,
                "next_payment_at": subscription.next_payment_at,
            },
        },
        status=200,
    )


@api.post("/cancel")
def cancel(request):
    user_id = get_user_id(request)
    if user_id is None:
        return Response({"error": "Authentication required"}, status=401)

    subscription = models.Subscription.objects.filter(
        user_id=user_id, status="active"
    ).first()
    if subscription is None:
        return Response({"error": "No active subscription"}, status=404)

    try:
        services.cancel_subscription(subscription)
    except services.PaystackError as error:
        return Response({"error": str(error)}, status=502)

    return Response(
        {"entitled": services.is_entitled(user_id), "subscribed": False}, status=200
    )
