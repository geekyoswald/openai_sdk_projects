"""Reviewer agent that approves or rejects the chosen draft."""

import re

from pydantic import BaseModel
from agents import Agent, Runner, function_tool

from sdr.config import COMPANY, COMPANY_DESCRIPTION, DECISION_MODEL
from sdr.knowledge import facts_text, guidelines_text, search_many, source_names
from sdr.telegram import log_step


class Review(BaseModel):
    approved: bool
    feedback: str
    checks: list[str]


REVIEWER_PROMPT = f"""You are a strict reviewer of cold emails for {COMPANY} ({COMPANY_DESCRIPTION}).
You get the brief, the chosen draft, why it was chosen, the company facts and the messaging guidelines.

Approve only if ALL of these are true:
1. It follows the brief: right audience, topic and tone, and it includes everything the brief asks for,
   EXCEPT anything the messaging guidelines say we must never claim or do. Those rules beat the brief:
   an email that follows the brief into a forbidden claim must be rejected, and an email that refuses the
   forbidden part and says so politely is correct.
   When the brief asks for something specific (deadlines, prices, customers), the email must state the concrete facts
   from the company facts, not vague wording. An email that leaves out something the brief asked for must be rejected.
2. It gives one clear, specific benefit, not vague hype ("revolutionize", "game-changer").
3. It ends with one clear, low-effort call to action (e.g. a 15-minute call or the free pilot).
4. It's short: about 150 words or less, easy to skim.
5. It doesn't contradict the company facts, and any product detail (feature, price, customer name, time saved) comes from them.
   The brief comes from the sales team, so anything it asks for or states (an offer, a term, a deadline) is allowed even
   if it isn't in the facts; check that the email states it as asked and that any arithmetic is right.
   Reject invented specifics too: a duration, date, number or name that is in neither the facts nor the brief.
   Saying the same thing in different words is fine. Reject only for a claim that contradicts the facts or adds
   a product detail the facts don't have. Name it in the feedback.
6. It breaks none of the "claims we must never make" in the guidelines.
7. It's respectful, with no stereotypes.
8. It uses the sign-off from the brief, with no placeholders like [Your name].

If two company facts disagree, the one with the later "last updated" date wins.

In `checks`, write one short line per point you verified, starting with "✔ " if it passed or "✘ " if it failed,
and name the specific thing you checked (for example "✔ Deadlines match the documents: 30 March 2028, 28 March 2029",
"✔ No promise of results", "✔ Signed Head of Sales"). 4 to 6 lines, no more.

If any point fails, reject it. The feedback must name the failed points and say exactly what to change.
Never tell the writer to remove something the brief asked for. Never suggest adding numbers or claims that are neither in the company facts nor in the brief."""

reviewer = Agent(
    name="Reviewer",
    instructions=REVIEWER_PROMPT,
    model=DECISION_MODEL,  # fact-checking needs the stronger model; gpt-4o-mini invented objections
    output_type=Review,
)


async def build_review_input(brief: str, draft: str, reason: str) -> tuple[str, str]:
    """What the reviewer reads: the draft plus the company facts to check its claims against.
    Also returns the names of the source files, for the progress message."""
    # Search with the brief too, so facts the brief asked for are visible even if the draft left them out.
    chunks = await search_many([draft, brief], k=3, limit=6)
    text = (
        f"Brief:\n{brief}\n\nChosen draft:\n{draft}\n\nWhy it was chosen:\n{reason}\n\n"
        f"Company facts:\n{facts_text(chunks)}\n\nMessaging guidelines:\n{guidelines_text()}"
    )
    return text, source_names(chunks)


# The code (not the LLM) keeps track of reviews, so the limits can't be ignored.
# One request runs at a time (the server uses a lock), so a simple module variable is enough.
review_state = {"reviews": 0, "approved": False}


def reset_review_state() -> None:
    """Called at the start of every request."""
    review_state["reviews"] = 0
    review_state["approved"] = False


@function_tool
async def review_draft(brief: str, writer: str, chosen_draft: str, reason: str) -> str:
    """Ask the reviewer to approve or reject the chosen draft.

    Args:
        brief: What the user asked for.
        writer: Which writer wrote the chosen draft: formal, friendly or short.
        chosen_draft: The email body you picked.
        reason: Why you picked it (one short sentence).
    """
    if review_state["approved"]:
        return "ALREADY APPROVED. Hand off to the email agent now."

    review_state["reviews"] += 1
    first_review = review_state["reviews"] == 1

    if first_review:
        log_step(f"🏆 Sales manager picked the {writer} draft: {reason}")
    else:
        log_step(f"🔁 Rewritten {writer} draft sent back to the reviewer")
    review_input, sources = await build_review_input(brief, chosen_draft, reason)
    print(f"📚 Reviewer looked up: {sources}", flush=True)  # terminal only
    log_step("🧪 Reviewer is checking the draft against the company documents...")
    result = await Runner.run(reviewer, review_input)
    review: Review = result.final_output

    # What the reviewer checked, plus the word count, which code can measure exactly.
    words = len(re.sub(r"<[^>]+>", " ", chosen_draft).split())
    report = "\n".join([*review.checks, f"{'✔' if words <= 160 else '✘'} {words} words"])

    # At most one rejection: the second review always approves, so the agents can't loop.
    if review.approved or not first_review:
        review_state["approved"] = True
        if review.approved:
            log_step(f"✅ Reviewer approved the draft. What it checked:\n{report}")
        else:  # second review: the one-rejection limit applies, so the human decides
            log_step(f"⚠️ Rewrite passed on to you (the reviewer rejects once per request). Check the ✘ lines:\n{report}")
        return "APPROVED. Hand off this exact draft to the email agent now. Don't rewrite it."

    log_step(f"❌ Reviewer rejected the draft. What it checked:\n{report}\n\nWhat to change: {review.feedback}")
    return f"REJECTED. Rewrite once with the same writer using this feedback, then review again:\n{review.feedback}"
