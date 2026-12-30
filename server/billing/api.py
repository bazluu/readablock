import json

from django.conf import settings
from django.contrib.auth.models import User
from django.http import HttpResponse

from ninja import NinjaAPI, Schema
from ninja.responses import Response

from billing import models, services

api = NinjaAPI(urls_namespace="billing")


def get_user_id(request):
    return request.session.get("user_id")


class CheckoutSchema(Schema):
    plan_code: str


@api.get("/status/")
def billing_status(request):
    user_id = get_user_id(request)
    if user_id is None:
        return Response({"error": "Authentication required"}, status=401)

    return Response({"entitled": services.is_entitled(user_id)}, status=200)


@api.post("/checkout/")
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


@api.get("/verify/")
def verify(request, reference: str):
    user_id = get_user_id(request)
    if user_id is None:
        return Response({"error": "Authentication required"}, status=401)

    try:
        result = services.confirm_payment(reference)
    except services.PaystackError as error:
        return Response({"error": str(error)}, status=502)

    return Response({"entitled": services.is_entitled(user_id), **result}, status=200)


@api.post("/webhook/")
def paystack_webhook(request):
    if not services.is_valid_signature(request.body, request.headers.get("x-paystack-signature")):
        return HttpResponse(status=401)

    try:
        event, data = services.parse_event(request.body)
    except (KeyError, json.JSONDecodeError):
        return HttpResponse(status=400)

    # Always acknowledge with 200 so Paystack does not retry the event.
    services.handle_event(event, data)

    return HttpResponse(status=200)
