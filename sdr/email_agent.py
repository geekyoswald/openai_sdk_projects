"""Email agent: turns the approved draft into a subject line and an HTML body.

It doesn't send anything. The pipeline sends the email afterwards with plain code,
so an LLM can never send twice or to the wrong person.
"""

from pydantic import BaseModel
from agents import Agent, ModelSettings, Runner, function_tool

from sdr.config import OPENAI_MODEL
from sdr.email_template import EmailLayout, render_email


class FinalEmail(BaseModel):
    subject: str
    html_body: str


subject_writer = Agent(
    name="Subject writer",
    instructions="Write one short subject line that matches the email body. No clickbait or fake urgency.",
    model=OPENAI_MODEL,
)

html_formatter = Agent(
    name="HTML formatter",
    instructions=(
        "You get the text of an email. Split it into its parts for the layout: the greeting, the body paragraphs, "
        "the sign-off lines, and a short button label taken from the call to action (for example 'Book a free first call'). "
        "Copy the wording exactly. Don't change, add or remove anything."
    ),
    model=OPENAI_MODEL,
    output_type=EmailLayout,
)

# The rendered HTML is kept here, so it reaches the pipeline exactly as the template made it
# (an LLM should not have to copy a block of HTML). One request runs at a time.
email_state = {"html": ""}


@function_tool
async def format_as_html(body: str, subject: str) -> str:
    """Lay out the email body as HTML: splits it into parts, then fills the email template.

    Args:
        body: The final email body.
        subject: The subject line.
    """
    layout: EmailLayout = (await Runner.run(html_formatter, body)).final_output
    email_state["html"] = render_email(layout, subject)
    return "HTML is ready. Return it as the html_body."


EMAIL_AGENT_PROMPT = """You get the final email body.
1. Use write_subject to get a subject line.
2. Then use format_as_html with the body and that subject.
Return the subject, and for html_body just write "ready" (the layout is handled for you)."""

email_agent = Agent(
    name="Email agent",
    instructions=EMAIL_AGENT_PROMPT,
    model=OPENAI_MODEL,
    tools=[
        subject_writer.as_tool(tool_name="write_subject", tool_description="Write a subject line for the email body."),
        format_as_html,
    ],
    output_type=FinalEmail,
    model_settings=ModelSettings(parallel_tool_calls=False),  # the subject comes first, then the layout
    handoff_description="Writes the subject line and HTML for the approved email.",
)
