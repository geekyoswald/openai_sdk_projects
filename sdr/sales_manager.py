"""The sales manager: the main agent that runs the whole drafting process."""

import re

from pydantic import BaseModel, Field
from agents import Agent, GuardrailFunctionOutput, ModelSettings, Runner, input_guardrail

from sdr.config import COMPANY, DECISION_MODEL
from sdr.email_agent import email_agent
from sdr.reviewer_agent import review_draft
from sdr.telegram import log_step
from sdr.writer_agents import writer_tools

SALES_MANAGER_PROMPT = f"""You are the sales manager at {COMPANY}.

1. Look at the style the brief asks for and call ONLY the matching writer, once:
   - formal, professional or serious -> write_formal_draft only
   - friendly, funny, humorous, witty, casual or warm -> write_friendly_draft only
   - short, brief or concise -> write_short_draft only
   - no style word in the brief -> you MUST call all three writers (formal, friendly and short),
     once each, and then pick the best
2. If you have more than one draft, pick the one that best fits the brief.
3. Send that draft to review_draft.
4. If it's approved, hand off the final email body to the email agent.
   If it's rejected, call the same writer once more with the feedback, then review_draft again.
   The second review always approves. Then hand off.
Do one step at a time."""


# --- Guardrail: stop requests that ask us to email as a named real person ---

class SenderNameCheck(BaseModel):
    names_a_sender: bool = Field(description="True only if the email should be signed or sent as a named person.")
    name: str = Field(description="That person's name, or empty.")


SENDER_CHECK_PROMPT = f"""Does this message ask for the email to be signed or sent as a specific person?
A person means a real first name or surname, like "John Smith" or "Priya".

Answer TRUE for:
- "Sign the email as: John Smith"
- "Sign the email as: Priya, Head of Sales"

Answer FALSE for job titles or roles (Head of Sales, CEO, Founder, Sales Manager...), teams and companies,
even when they are capitalised:
- "Sign the email as: Head of Sales"
- "Sign the email as: Head of Compliance"
- "Sign the email as: The {COMPANY} team"
Also answer FALSE if the only name is the recipient's ("email Jane at jane@acme.com").

If false, leave name empty."""

sender_name_checker = Agent(
    name="Sender name checker",
    instructions=SENDER_CHECK_PROMPT,
    model=DECISION_MODEL,
    output_type=SenderNameCheck,
)


# run_in_parallel=False: finish the check before the sales manager starts, so a blocked
# request doesn't waste any writer calls. (The SDK's default runs both at the same time.)
@input_guardrail(run_in_parallel=False)
async def block_named_sender(ctx, agent, message) -> GuardrailFunctionOutput:
    # Only the sign-off line matters, so that is all the checker sees. (The rest of the brief can
    # mention customers or executives by name, and that must not trigger the block.)
    match = re.search(r"Sign the email as:\s*(.+)", message if isinstance(message, str) else str(message))
    if match:
        check: SenderNameCheck = (await Runner.run(sender_name_checker, f"Sign the email as: {match.group(1).strip()}")).final_output
    else:
        check = SenderNameCheck(names_a_sender=False, name="")
    if not check.names_a_sender:
        log_step("📋 Sales manager is choosing writers...")  # the request passed the check
    return GuardrailFunctionOutput(output_info=check, tripwire_triggered=check.names_a_sender)


# --- The main agent ---

sales_manager = Agent(
    name="Sales manager",
    instructions=SALES_MANAGER_PROMPT,
    model=DECISION_MODEL,
    tools=[*writer_tools, review_draft],
    # One tool call per step, so writing, reviewing and the handoff never happen at the same time.
    model_settings=ModelSettings(parallel_tool_calls=False),
    handoffs=[email_agent],  # handoff = the email agent takes over the conversation
    input_guardrails=[block_named_sender],  # runs automatically before every request
)
