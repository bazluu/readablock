import secrets

import requests
from django.conf import settings

MAILERSEND_API_URL = "https://api.mailersend.com/v1/email"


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
