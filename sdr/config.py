"""Settings read from .env, plus the LLM models the agents use."""

import os
from pathlib import Path

from dotenv import load_dotenv
from openai import AsyncOpenAI
from agents import OpenAIChatCompletionsModel

load_dotenv(Path(__file__).resolve().parent.parent / ".env", override=True)

# Small, cheap OpenAI model for the parser, reviewer, subject and HTML agents.
OPENAI_MODEL = "gpt-4o-mini"

# Slightly stronger model for the agents that make decisions: the sales manager (which writers
# to call), the guardrail and the reviewer (fact-checking). In testing, gpt-4o-mini often ignored
# "use all three writers", mistook job titles like "VP of Marketing" for names, and rejected true
# drafts for made-up reasons.
DECISION_MODEL = "gpt-4.1-mini"

MAX_TURNS = int(os.getenv("SDR_MAX_TURNS", "28"))
TRACE_NAME = os.getenv("WORKFLOW_TRACE_NAME", "Automated SDR")

# Which company the agents write for. The defaults are Quillport (a made-up helpdesk); set these in .env to switch.
COMPANY = os.getenv("COMPANY_NAME", "Quillport")
COMPANY_DESCRIPTION = os.getenv("COMPANY_DESCRIPTION", "a helpdesk software company for small and mid-sized support teams")
KNOWLEDGE_FOLDER = os.getenv("KNOWLEDGE_FOLDER", "knowledge")
EXAMPLE_QUESTION = os.getenv("EXAMPLE_QUESTION", "How much does the Growth plan cost?")
EXAMPLE_EMAIL_TOPIC = os.getenv("EXAMPLE_EMAIL_TOPIC", "our shared inbox for support teams")


def require_env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"{name} is missing in .env")
    return value


def deepseek_model() -> OpenAIChatCompletionsModel:
    """DeepSeek has an OpenAI-compatible API, so we point the OpenAI client at it."""
    client = AsyncOpenAI(
        base_url="https://api.deepseek.com/v1",
        api_key=require_env("DEEPSEEK_API_KEY"),
    )
    return OpenAIChatCompletionsModel(model="deepseek-chat", openai_client=client)
