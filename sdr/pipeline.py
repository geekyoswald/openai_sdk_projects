"""The email flow: draft_email -> (a human approves in Telegram) -> send_draft.

run_pipeline() does both steps back to back, for testing from the terminal.
"""

import html as html_lib
import re

from agents import Runner, trace
from agents.exceptions import InputGuardrailTripwireTriggered, MaxTurnsExceeded

from sdr.config import MAX_TURNS, TRACE_NAME
from sdr.email_agent import FinalEmail, email_state
from sdr.parser_agent import is_valid_email, request_parser, writer_brief
from sdr.reviewer_agent import reset_review_state
from sdr.sales_manager import sales_manager
from sdr.sendgrid_client import send_email
from sdr.telegram import log_step


def email_to_text(html_body: str) -> str:
    """A plain-text version of the email, to show in Telegram."""
    text = html_body.split("<!--footer-->")[0]  # the small print isn't shown in Telegram
    text = re.sub(r"<a [^>]*>(.*?)</a>", r"👉 [button: \1]", text)
    text = re.sub(r"</(p|div|h\d)>|<br\s*/?>", "\n\n", text)
    text = re.sub(r"<li[^>]*>", "• ", text)
    text = re.sub(r"</li>", "\n", text)
    text = html_lib.unescape(re.sub(r"<[^>]+>", "", text))
    return re.sub(r"\n{3,}", "\n\n", text).strip()


async def _run_agents(brief: str, recipient: str) -> dict:
    """Run the sales manager and return {"ok": True, "draft": {...}} or {"ok": False, "error": ...}."""
    reset_review_state()
    email_state["html"] = ""
    try:
        result = await Runner.run(sales_manager, brief, max_turns=MAX_TURNS)
    except InputGuardrailTripwireTriggered:
        log_step("🛑 Blocked: the request asks to send as a named person")
        return {"ok": False, "error": "blocked_by_guardrail"}
    except MaxTurnsExceeded:
        log_step("⚠️ Stopped: the agents used up their step limit")
        return {"ok": False, "error": "max_turns_exceeded"}

    email = result.final_output
    if not isinstance(email, FinalEmail):
        log_step("⚠️ The agents finished without a final email")
        return {"ok": False, "error": "no_final_email"}

    # The template output is kept in email_state, so use that rather than what the agent typed back.
    html_body = email_state["html"] or re.sub(r"^\s*```(?:html)?|```\s*$", "", email.html_body).strip()
    draft = {"recipient_email": recipient, "subject": email.subject, "html_body": html_body, "brief": brief}
    return {"ok": True, "draft": draft}


async def draft_email(message: str, history: str = "") -> dict:
    """Turn a plain-English request into a draft. Nothing is sent."""
    # trace() groups every agent call of this run in the OpenAI Traces dashboard.
    with trace(TRACE_NAME):
        log_step("🧠 Reading your request...")
        parser_input = f"Recent conversation:\n{history}\n\nNew message:\n{message}" if history else message
        parsed = (await Runner.run(request_parser, parser_input)).final_output

        if not is_valid_email(parsed.recipient_email):
            log_step("❌ Couldn't find a valid email address in your message")
            return {"ok": False, "error": "no_valid_email"}
        log_step(f"✅ Recipient: {parsed.recipient_email}")
        return await _run_agents(writer_brief(parsed), parsed.recipient_email)


async def redraft_email(draft: dict, feedback: str) -> dict:
    """Write the email again, taking your feedback into account. Same recipient, nothing is sent."""
    brief = (
        f"{draft['brief']}\n\n"
        f"A previous version of the email was:\n{email_to_text(draft['html_body'])}\n\n"
        f"The user read it and asked for these changes: {feedback}\n"
        "Write a new version with those changes. If the changes ask for a different style or tone, "
        "follow the changes instead of the original tone."
    )
    with trace(TRACE_NAME):
        log_step("🔁 Rewriting with your feedback...")
        return await _run_agents(brief, draft["recipient_email"])


def send_draft(draft: dict) -> dict:
    """Plain code sends the approved draft, once, to the address we checked."""
    log_step("📤 Sending email...")
    try:
        send_email(draft["recipient_email"], draft["subject"], draft["html_body"])
    except RuntimeError as error:
        log_step(f"❌ Email failed: {error}")
        return {"sent": False, "error": str(error)}
    log_step(f"✅ Email sent to {draft['recipient_email']}")
    return {"sent": True, "recipient_email": draft["recipient_email"], "subject": draft["subject"]}


async def run_pipeline(message: str) -> dict:
    """Draft and send straight away, with no approval step. Used by run.py for quick tests."""
    result = await draft_email(message)
    if not result["ok"]:
        return {"sent": False, "error": result["error"]}
    return send_draft(result["draft"])
