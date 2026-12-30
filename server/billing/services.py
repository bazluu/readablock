import hashlib
import hmac
import json
from datetime import datetime, timezone as dt_timezone
from urllib.parse import quote

import requests
from django.conf import settings
from django.contrib.auth.models import User
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from billing import models
from core.models import UserMeta

PAYSTACK_API_BASE = "https://api.paystack.co"

VALID_SUBSCRIPTION_STATUSES = {choice for choice, _ in models.Subscription.STATUS_CHOICES}


class PaystackError(Exception):
    pass


class PaymentOwnershipError(Exception):
    """The payment being verified does not belong to the requesting user."""



def is_entitled(user_id) -> bool:
    """
    Using the app requires an active subscription. Superusers and users
    granted free access in the admin are exempt.
    """
    if User.objects.filter(id=user_id, is_superuser=True).exists():
        return True

    if UserMeta.objects.filter(user_id=user_id, free_access=True).exists():
        return True

    return models.Subscription.objects.filter(user_id=user_id, status="active").exists()


def is_valid_signature(raw_body: bytes, signature: str | None) -> bool:
    """
    Paystack signs every webhook payload with HMAC-SHA512 using the secret key,
    sent in the x-paystack-signature header.
    """
    secret = settings.PAYSTACK_SECRET_KEY
    if not secret or not signature:
        return False

    expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha512).hexdigest()

    return hmac.compare_digest(expected, signature)


def parse_event(raw_body: bytes) -> tuple[str, dict]:
    payload = json.loads(raw_body)

    return payload["event"], payload.get("data") or {}


def parse_paystack_datetime(value):
    if not value:
        return None

    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value, tz=dt_timezone.utc)

    return parse_datetime(value)


def resolve_user(data: dict):
    email = (data.get("customer") or {}).get("email")

    return User.objects.filter(email=email).first() if email else None


def resolve_plan(plan_data: dict | None):
    """
    Plans are seeded locally, but fall back to creating one from the Paystack
    payload so plans added on the Paystack dashboard without a local seed still
    resolve.
    """
    code = (plan_data or {}).get("plan_code")
    if not code:
        return None

    plan, _ = models.Plan.objects.get_or_create(
        code=code,
        defaults={
            "name": plan_data.get("name") or code,
            "amount": plan_data.get("amount") or 0,
            "currency": plan_data.get("currency") or "ZAR",
            "interval": plan_data.get("interval") or "monthly",
        },
    )

    return plan


def upsert_subscription(data: dict, status: str | None = None) -> None:
    """
    Create or update a Subscription from a Paystack subscription payload.
    The payload's own status wins unless an explicit status override is passed.
    A payload without customer or plan can only update an existing subscription.
    """
    code = data.get("subscription_code")
    if not code:
        print("Paystack subscription payload missing subscription_code")
        return

    subscription = models.Subscription.objects.filter(subscription_code=code).first()
    if subscription is None:
        user = resolve_user(data)
        plan = resolve_plan(data.get("plan"))

        if user is None or plan is None:
            print(f"Paystack: no matching user or plan for subscription {code}")
            return

        subscription = models.Subscription(subscription_code=code, user=user, plan=plan)
        subscription.customer_code = (data.get("customer") or {}).get("customer_code", "")
        subscription.email_token = data.get("email_token", "")

    payload_status = data.get("status")
    if status is None and payload_status in VALID_SUBSCRIPTION_STATUSES:
        status = payload_status
    if status is None:
        status = "active"

    subscription.status = status
    subscription.start_at = parse_paystack_datetime(data.get("createdAt")) or subscription.start_at
    subscription.next_payment_at = (
        parse_paystack_datetime(data.get("next_payment_date")) or subscription.next_payment_at
    )
    subscription.cancelled_at = parse_paystack_datetime(data.get("cancelled_at")) or (
        timezone.now() if status == "cancelled" else subscription.cancelled_at
    )
    subscription.save()


def handle_subscription_create(data: dict) -> None:
    upsert_subscription(data)


def handle_subscription_not_renewing(data: dict) -> None:
    # The customer opted out; the plan model has no "not renewing" state, so the
    # subscription is treated as inactive from this point.
    upsert_subscription(data, status="inactive")


def handle_subscription_disabled(data: dict) -> None:
    upsert_subscription(data, status="cancelled")


def handle_invoice_update(data: dict) -> None:
    code = data.get("subscription")
    if not code:
        return

    subscription = models.Subscription.objects.filter(subscription_code=code).first()
    if subscription is None:
        print(f"Paystack webhook: no subscription for invoice update {data.get('invoice_code')}")
        return

    # The payload's status can be an invoice status ("success", "failed") rather
    # than a subscription status, so only apply known subscription statuses.
    if data.get("status") in VALID_SUBSCRIPTION_STATUSES:
        subscription.status = data["status"]

    next_payment_at = parse_paystack_datetime(data.get("next_payment_date"))
    if next_payment_at:
        subscription.next_payment_at = next_payment_at

    subscription.save()


def handle_invoice_payment_failed(data: dict) -> None:
    """
    A subscription renewal charge failed (e.g. expired card). Mark the
    subscription past_due so access reflects reality; a later successful
    charge recovers it (see handle_charge_success).
    """
    code = data.get("subscription")
    if not code:
        return

    subscription = models.Subscription.objects.filter(subscription_code=code).first()
    if subscription is None:
        print(f"Paystack webhook: no subscription for failed invoice {data.get('invoice_code')}")
        return

    if subscription.status == "active":
        subscription.status = "past_due"
        subscription.save()


def handle_charge_success(data: dict) -> None:
    subscription = None
    sub_data = data.get("subscription")
    code = sub_data.get("subscription_code") if isinstance(sub_data, dict) else sub_data

    if code:
        subscription = models.Subscription.objects.filter(subscription_code=code).first()
        # A successful charge recovers a subscription that missed payments.
        if subscription and subscription.status in ("past_due", "attention"):
            subscription.status = "active"
            subscription.save()

    models.Transaction.objects.update_or_create(
        reference=data["reference"],
        defaults={
            "subscription": subscription,
            "amount": data["amount"],
            "currency": data.get("currency", "ZAR"),
            "status": data.get("status", "success"),
            "paid_at": parse_paystack_datetime(data.get("paid_at")),
            "raw": data,
        },
    )


def paystack_headers() -> dict:
    return {"Authorization": f"Bearer {settings.PAYSTACK_SECRET_KEY}"}


def raise_paystack_error(response: requests.Response) -> None:
    try:
        message = response.json().get("message")
    except ValueError:
        message = None

    raise PaystackError(message or f"Paystack request failed ({response.status_code})")


def initialize_checkout(email: str, plan_code: str, callback_url: str) -> dict:
    """
    Start a Paystack checkout for a plan. Returns the transaction data,
    including the hosted authorization_url the user pays on.
    """
    if not settings.PAYSTACK_SECRET_KEY:
        raise PaystackError("Paystack is not configured")

    try:
        response = requests.post(
            f"{PAYSTACK_API_BASE}/transaction/initialize",
            headers=paystack_headers(),
            json={"email": email, "plan": plan_code, "callback_url": callback_url},
            timeout=15,
        )
    except requests.RequestException as error:
        raise PaystackError(f"Could not reach Paystack: {error}") from error

    if not response.ok:
        raise_paystack_error(response)

    payload = response.json()
    if not payload.get("status"):
        raise PaystackError(payload.get("message") or "Paystack rejected the checkout request")

    return payload["data"]


def get_transaction(reference: str) -> dict:
    """
    Fetch a transaction from Paystack by reference.
    """
    try:
        response = requests.get(
            f"{PAYSTACK_API_BASE}/transaction/verify/{quote(reference, safe='')}",
            headers=paystack_headers(),
            timeout=15,
        )
    except requests.RequestException as error:
        raise PaystackError(f"Could not reach Paystack: {error}") from error

    if not response.ok:
        raise_paystack_error(response)

    return response.json().get("data") or {}


def get_active_subscription(customer_id, plan_code: str | None = None) -> dict | None:
    """
    An active subscription for a customer from the Paystack API, optionally
    restricted to a plan. Used to recover the subscription row when no local
    record exists yet. Takes the numeric customer id, which is what Paystack's
    subscription list endpoint filters on.
    """
    try:
        response = requests.get(
            f"{PAYSTACK_API_BASE}/subscription",
            headers=paystack_headers(),
            params={"customer": customer_id, "perPage": 10},
            timeout=15,
        )
    except requests.RequestException as error:
        raise PaystackError(f"Could not reach Paystack: {error}") from error

    if not response.ok:
        raise_paystack_error(response)

    subscriptions = response.json().get("data") or []
    for subscription in subscriptions:
        if subscription.get("status") != "active":
            continue
        if plan_code and (subscription.get("plan") or {}).get("plan_code") != plan_code:
            continue

        return subscription

    return None


def cancel_subscription(subscription) -> None:
    """
    Opt out of renewal on Paystack and mirror the not-renewing state locally,
    so the cancellation takes effect immediately.
    """
    if not settings.PAYSTACK_SECRET_KEY:
        raise PaystackError("Paystack is not configured")

    try:
        response = requests.post(
            f"{PAYSTACK_API_BASE}/subscription/disable",
            headers=paystack_headers(),
            json={
                "code": subscription.subscription_code,
                "token": subscription.email_token,
            },
            timeout=15,
        )
    except requests.RequestException as error:
        raise PaystackError(f"Could not reach Paystack: {error}") from error

    if not response.ok:
        raise_paystack_error(response)

    payload = response.json()
    if not payload.get("status"):
        raise PaystackError(payload.get("message") or "Paystack rejected the cancellation")

    subscription.status = "inactive"
    subscription.save()


def confirm_payment(reference: str, user) -> dict:
    """
    Verify a charge with Paystack and record the resulting transaction and
    subscription locally. Raises PaymentOwnershipError when the charge belongs
    to a different customer, before anything is written.
    """
    data = get_transaction(reference)

    if data.get("status") != "success":
        return {"paid": False, "status": data.get("status")}

    customer = data.get("customer") or {}
    email = customer.get("email") or ""
    if not email or email.lower() != user.email.lower():
        raise PaymentOwnershipError()

    handle_charge_success(data)

    sub = data.get("subscription")
    code = sub.get("subscription_code") if isinstance(sub, dict) else sub

    if not code or not models.Subscription.objects.filter(subscription_code=code).exists():
        # Verify responses return plan and customer codes as plain strings.
        customer = data.get("customer")
        customer_id = customer.get("id") if isinstance(customer, dict) else None
        plan = data.get("plan")
        plan_code = plan.get("plan_code") if isinstance(plan, dict) else plan

        if customer_id:
            try:
                active = get_active_subscription(customer_id, plan_code)
            except PaystackError as error:
                print(f"Paystack subscription lookup failed: {error}")
                active = None

            if active:
                upsert_subscription(active)

    return {"paid": True, "status": "success"}
