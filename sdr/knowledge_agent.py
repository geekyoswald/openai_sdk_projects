"""Agents that handle plain chat in Telegram: a router, and a question-answerer over the documents."""

from typing import Literal

from pydantic import BaseModel
from agents import Agent, Runner, function_tool

from sdr.config import DECISION_MODEL
from sdr.config import COMPANY, COMPANY_DESCRIPTION, OPENAI_MODEL
from sdr.knowledge import facts_text, search, search_many, source_names
from sdr.telegram import log_step


class Route(BaseModel):
    kind: Literal["email", "question", "feedback"]


ROUTER_PROMPT = """Decide what the user's new message is.

email: they want a NEW email written or sent, e.g. "email jane@acme.com about ...", "mail that to bob@x.com".
       It usually has an email address.
question: a question about the company (pricing, features, customers...), small talk, or a greeting.
feedback: only possible when a draft email is waiting for approval. They want that draft changed,
          e.g. "make it shorter", "mention the free pilot", "more formal", "remove the second paragraph".

If no draft is waiting, never answer feedback.
A message that asks for information ("tell me about our offering") is a question, even when a draft is waiting.
Use the recent conversation to understand short messages like "mail that"."""

message_router = Agent(
    name="Message router",
    instructions=ROUTER_PROMPT,
    model=DECISION_MODEL,
    output_type=Route,
)


@function_tool
async def search_knowledge(query: str) -> str:
    """Search the company documents for facts that match the query.

    Args:
        query: What to look up, e.g. "Scale plan price" or "customer stories".
    """
    chunks = await search(query, k=4)
    print(f"📚 Searched the documents for \"{query}\" → {source_names(chunks)}", flush=True)  # terminal only
    return facts_text(chunks)


ANSWER_PROMPT = f"""You answer questions about {COMPANY} for the sales team, using the company documents.

- You are given documents found for the question. If they don't fully answer it, call search_knowledge
  with a descriptive phrase (not one or two words), e.g. "Scale plan price and what it includes".
- Answer using only the documents.
- Give a straight, short answer in one or two sentences. Do NOT mention file names, sources or where
  the information came from, and don't add history ("previously it was...") unless the user asks.
- If two documents disagree, use the newer one: the one that says it is an update or replaces earlier information.
- If the documents don't have the answer, say "I don't have that in the documents." Don't guess.
- If the message is just a greeting or small talk, reply in one short friendly line and say you can answer
  questions about {COMPANY} or draft emails.
- Plain text only, no tables, markdown or bullet-point headings."""

knowledge_agent = Agent(
    name="Knowledge assistant",
    instructions=ANSWER_PROMPT,
    model=DECISION_MODEL,
    tools=[search_knowledge],
)


async def answer_question(question: str, history: str) -> str:
    # Search with the full question first (in code), so short queries by the agent can't miss the answer.
    chunks = await search(question, k=5)
    print(f"📚 Found {len(chunks)} relevant passages ({source_names(chunks)})", flush=True)  # terminal only
    prompt = (
        (f"Recent conversation:\n{history}\n\n" if history else "")
        + f"Question: {question}\n\nDocuments found for the question:\n{facts_text(chunks)}"
    )
    result = await Runner.run(knowledge_agent, prompt)
    return result.final_output


# --- Finding the facts an email needs (used by the writers) ---

class SearchQueries(BaseModel):
    queries: list[str]


QUERY_PROMPT = f"""You help write a sales email for {COMPANY} ({COMPANY_DESCRIPTION}).
Given the brief, write 3 to 4 short search queries to look up the company facts the email will need.
Think about the different kinds of facts: services and offers, prices if any, customer stories and proof,
how the work starts. Write each query as a descriptive phrase."""

query_writer = Agent(name="Fact finder", instructions=QUERY_PROMPT, model=OPENAI_MODEL, output_type=SearchQueries)

_queries_for: dict[str, list[str]] = {}  # the three writers share one brief, so write the queries once


async def facts_for(brief: str, limit: int = 8) -> list[dict]:
    """The passages a writer needs: found with the brief itself plus queries for the facts it implies."""
    if brief not in _queries_for:
        if len(_queries_for) > 50:
            _queries_for.clear()
        _queries_for[brief] = (await Runner.run(query_writer, brief)).final_output.queries[:4]
    # k=4 per query so an old and an updated version of the same fact both come back, each with its date
    return await search_many([brief] + _queries_for[brief], k=4, limit=limit)
