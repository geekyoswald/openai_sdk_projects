"""Agent that splits the user's message into recipient, sign-off and brief."""

import re

from pydantic import BaseModel, Field
from agents import Agent

from sdr.config import COMPANY, OPENAI_MODEL


class ParsedRequest(BaseModel):
    recipient_email: str = Field(description="The recipient's email address, or empty if there isn't one.")
    sign_off: str = Field(
        description="Who the email should be signed as, e.g. 'Head of Sales'. Empty if the user didn't say."
    )
    brief: str = Field(description="What the email should be about: audience, goal and tone/style.")


PARSER_PROMPT = """Split the user's message into three fields.

recipient_email: the one email address the email should go to. Remove things like "mailto:" or brackets.
If there is no email address, leave it empty. Never make one up.

sign_off: who the email should be signed as, if the user said (e.g. "sign it as Head of Sales" -> "Head of Sales").
Otherwise leave it empty.

brief: everything else, i.e. what the email should say and who it is for.
Keep any tone or style words exactly as the user wrote them (e.g. "funny", "formal", "short").
If the message points back at the earlier conversation ("mail that", "send this"), write a specific brief
from what was just discussed, so the brief makes sense without the conversation."""

request_parser = Agent(
    name="Request parser",
    instructions=PARSER_PROMPT,
    model=OPENAI_MODEL,
    output_type=ParsedRequest,
)

DEFAULT_SIGN_OFF = f"The {COMPANY} team"


def writer_brief(parsed: ParsedRequest) -> str:
    """The brief the writers get, with the sign-off spelled out so they never leave [Your name]."""
    return f"{parsed.brief}\n\nSign the email as: {parsed.sign_off.strip() or DEFAULT_SIGN_OFF}"


_EMAIL_PATTERN = re.compile(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$")


def is_valid_email(address: str) -> bool:
    """Double-check the LLM's answer with a plain regex before we send anything."""
    return bool(_EMAIL_PATTERN.fullmatch((address or "").strip()))
