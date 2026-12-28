"""The look of the email. Plain code, so the layout is always the same and can never be broken by an AI.

The HTML formatter agent only decides WHAT goes where (greeting, paragraphs, button text, sign-off).
This file turns those parts into HTML.
"""

import html
import os
from urllib.parse import quote

from pydantic import BaseModel, Field

from sdr.config import COMPANY

ACCENT = os.getenv("EMAIL_ACCENT_COLOR", "#2b6cb0")


class EmailLayout(BaseModel):
    greeting: str = Field(description='The opening line, e.g. "Hello Jane,". Empty if there is none.')
    paragraphs: list[str] = Field(description="The body paragraphs in order, without the greeting and the sign-off.")
    button_label: str = Field(description='The call to action as short button text, 2 to 5 words, e.g. "Book a free first call". Empty if there is no clear call to action.')
    sign_off: list[str] = Field(description='The closing lines, e.g. ["Best regards,", "Head of Sales"].')


def render_email(layout: EmailLayout, subject: str = "") -> str:
    esc = lambda text: html.escape(text.strip())
    paragraphs = "".join(
        f'<p style="margin:0 0 16px;line-height:1.6;">{esc(p)}</p>' for p in layout.paragraphs if p.strip()
    )
    greeting = f'<p style="margin:0 0 16px;line-height:1.6;">{esc(layout.greeting)}</p>' if layout.greeting.strip() else ""
    sign_off = "<br>".join(esc(line) for line in layout.sign_off if line.strip())

    # The button opens a reply to the sender's own address, so it works without any web page.
    reply_to = os.getenv("SENDGRID_FROM_EMAIL", "").strip()
    button = ""
    if layout.button_label.strip() and reply_to:
        link = f"mailto:{reply_to}?subject={quote('Re: ' + subject)}"
        button = (
            f'<p style="margin:24px 0;"><a href="{html.escape(link)}" '
            f'style="background:{ACCENT};color:#ffffff;text-decoration:none;padding:12px 22px;'
            f'border-radius:6px;font-weight:600;display:inline-block;">{esc(layout.button_label)}</a></p>'
        )

    return (
        '<div style="background:#f4f6f8;padding:24px 12px;">'
        '<div style="max-width:560px;margin:0 auto;background:#ffffff;border-radius:8px;'
        f'border-top:4px solid {ACCENT};padding:28px 32px;'
        'font-family:-apple-system,Segoe UI,Helvetica,Arial,sans-serif;font-size:15px;color:#1b2430;">'
        f"{greeting}{paragraphs}{button}"
        f'<p style="margin:0;line-height:1.6;">{sign_off}</p>'
        "</div><!--footer-->"
        f'<p style="max-width:560px;margin:12px auto 0;text-align:center;font-size:12px;color:#8a94a3;'
        f'font-family:-apple-system,Segoe UI,Helvetica,Arial,sans-serif;">Sent by {esc(COMPANY)}. '
        "Reply to this email if you would rather not hear from us.</p>"
        "</div>"
    )
