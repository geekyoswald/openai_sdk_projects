"""Three writer agents that draft the email in different styles (running on DeepSeek)."""

from agents import Agent, Runner, function_tool

from sdr.config import COMPANY, COMPANY_DESCRIPTION, deepseek_model
from sdr.knowledge import facts_text, guidelines_text, source_names
from sdr.knowledge_agent import facts_for
from sdr.reviewer_agent import review_state
from sdr.telegram import log_step

COMPANY_CONTEXT = f"""You write cold emails for {COMPANY}, {COMPANY_DESCRIPTION}. \
Write only the email body, no subject line."""

MAX_WORDS = 150  # the reviewer expects short emails

WRITING_RULES = f"""Rules:
- Keep the whole email, greeting and sign-off included, under {MAX_WORDS} words.
- Follow the brief for audience, region, industry and tone.
- Don't guess the recipient's gender or background. Use a neutral greeting unless the brief gives a name.
- No stereotypes and no jokes at anyone's expense.
- Use the company facts you are given for features, pricing, numbers and customers. If something isn't in the facts, don't claim it.
- The brief comes from the sales team: do what it asks and include any offer or terms it states. Take product details
  (features, prices, customers) from the company facts, and work out any figures from them.
- When the brief asks for something specific (deadlines, prices, customers), state the concrete facts from the company
  facts, such as the actual dates or figures. Vague wording like "a deadline is coming" is not enough.
- Don't invent specifics that are in neither the facts nor the brief (durations, dates, numbers, names, meeting lengths).
- If two company facts disagree, use the one with the later "last updated" date.
- Follow the messaging guidelines you are given. Their "never" rules beat the brief: if the brief asks for
  something they forbid (for example a guarantee), leave it out and say honestly what you can offer instead.
- End with the sign-off given in the brief. Never leave placeholders like [Your name] or [Company]."""

FORMAL_STYLE = "Style: calm, clear and businesslike."
FRIENDLY_STYLE = "Style: warm and personable. A light, clever line is fine if it suits the brief."
SHORT_STYLE = "Style: as short as possible while still polite and complete. No filler."


def _make_writer(name: str, style: str) -> Agent:
    return Agent(
        name=name,
        instructions=f"{COMPANY_CONTEXT}\n\n{style}\n\n{WRITING_RULES}",
        model=deepseek_model(),
    )


formal_writer = _make_writer("Formal writer", FORMAL_STYLE)
friendly_writer = _make_writer("Friendly writer", FRIENDLY_STYLE)
short_writer = _make_writer("Short writer", SHORT_STYLE)

# Each writer is wrapped in a tool, so the sales manager can call it like a function and get
# the draft back. The wrapper also posts a progress line, so you can see who is writing.

async def _draft(writer: Agent, brief: str) -> str:
    if review_state["approved"]:
        return "A draft is already approved. Don't write more; hand off to the email agent now."
    # RAG: look up the company facts that match this brief and put them in the prompt.
    chunks = await facts_for(brief)
    print(f"📚 {writer.name} found {len(chunks)} company facts ({source_names(chunks)})", flush=True)  # terminal only
    log_step(f"✍️ {writer.name} is drafting...")
    prompt = (
        f"{brief}\n\n"
        f"Company facts (the only source for product details, numbers and customers):\n{facts_text(chunks)}\n\n"
        f"Messaging guidelines:\n{guidelines_text()}"
    )
    draft = (await Runner.run(writer, prompt)).final_output
    # A prompt alone doesn't hold the limit, so count in code and ask once for a shorter version.
    words = len(draft.split())
    if words > MAX_WORDS:
        shorten = (
            f"{prompt}\n\nYour draft was {words} words:\n{draft}\n\n"
            f"Rewrite it in under {MAX_WORDS - 20} words. Keep what the brief asks for and drop the least important details."
        )
        draft = (await Runner.run(writer, shorten)).final_output
    return draft


@function_tool
async def write_formal_draft(brief: str) -> str:
    """Formal, businesslike email body. Use alone for formal/professional briefs; also one of the three drafts when no style is given.

    Args:
        brief: The brief, plus reviewer feedback when rewriting.
    """
    return await _draft(formal_writer, brief)


@function_tool
async def write_friendly_draft(brief: str) -> str:
    """Warm, light-hearted email body. Use alone for friendly/funny/casual briefs; also one of the three drafts when no style is given.

    Args:
        brief: The brief, plus reviewer feedback when rewriting.
    """
    return await _draft(friendly_writer, brief)


@function_tool
async def write_short_draft(brief: str) -> str:
    """Short, direct email body. Use alone for short/concise briefs; also one of the three drafts when no style is given.

    Args:
        brief: The brief, plus reviewer feedback when rewriting.
    """
    return await _draft(short_writer, brief)


writer_tools = [write_formal_draft, write_friendly_draft, write_short_draft]
