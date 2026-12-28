"""Sends an HTML email through SendGrid."""

import sendgrid
from sendgrid.helpers.mail import Content, Email, Mail, To

from sdr.config import require_env


def send_email(to_address: str, subject: str, html_body: str) -> int:
    """Send the email and return SendGrid's HTTP status code. Raises RuntimeError on failure."""
    client = sendgrid.SendGridAPIClient(api_key=require_env("SENDGRID_API_KEY"))
    mail = Mail(
        Email(require_env("SENDGRID_FROM_EMAIL")),
        To(to_address),
        subject,
        Content("text/html", html_body),
    )
    try:
        response = client.client.mail.send.post(request_body=mail.get())
    except Exception as error:
        # SendGrid puts the useful explanation in the response body.
        body = getattr(error, "body", b"") or b""
        detail = body.decode(errors="replace") if isinstance(body, bytes) else str(body)
        raise RuntimeError(f"SendGrid error: {detail or error}") from error
    return response.status_code
