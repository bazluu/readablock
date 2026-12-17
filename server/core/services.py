import secrets

import requests
from django.conf import settings
from django.core.cache import cache

MAILERSEND_API_URL = "https://api.mailersend.com/v1/email"

EMAIL_PIN_TIMEOUT = 600  # seconds


class MailerSendError(Exception):
    pass


def send_email(
    *,
    subject: str,
    to: list[str],
    text: str = "",
    html: str = "",
    from_email: str | None = None,
    from_name: str = "Readablock",
) -> None:
    """
    Send an email through the MailerSend API
    (https://developers.mailersend.com/api/v1/email).
    At least one of text or html must be provided.
    """
    api_key = settings.MAILERSEND_API_KEY
    if not api_key:
        raise MailerSendError("MAILERSEND_API_KEY is not configured")

    response = requests.post(
        MAILERSEND_API_URL,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json={
            "from": {"email": from_email or settings.DEFAULT_FROM_EMAIL, "name": from_name},
            "to": [{"email": email} for email in to],
            "subject": subject,
            "text": text,
            "html": html,
        },
        timeout=10,
    )

    if response.status_code != 202:
        raise MailerSendError(f"MailerSend returned {response.status_code}: {response.text}")


def generate_pin():
    return str(secrets.randbelow(900000) + 100000)


def send_verification_pin(user) -> None:
    """
    Generate a 6-digit PIN, store it in the cache keyed by user id, and email
    it to the user. verify_email_pin in app.api checks it on submission.
    """
    pin = generate_pin()
    cache.set(f"email_pin:{user.id}", pin, timeout=EMAIL_PIN_TIMEOUT)
    # verify_email locks attempts after MAX_PIN_ATTEMPTS failures "until a
    # resend", so issuing a fresh code must reset the guess counter.
    cache.delete(f"email_pin_attempts:{user.id}")

    send_email(
        subject="Your Readablock verification code",
        to=[user.email],
        text=f"Your Readablock verification code is {pin}. It expires in 10 minutes.",
        html=(
            "<p>Your Readablock verification code is:</p>"
            f'<p style="font-size:28px;font-weight:bold;letter-spacing:6px;">{pin}</p>'
            "<p>This code expires in 10 minutes.</p>"
        ),
    )


def email_pin_matches(user_id: int, pin: str) -> bool:
    stored = cache.get(f"email_pin:{user_id}")
    return stored is not None and secrets.compare_digest(
        stored.encode("utf-8"), pin.encode("utf-8")
    )
