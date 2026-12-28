"""Telegram bot server. Telegram sends every message and button press here.

    uvicorn server:app --port 8000
"""

import asyncio
import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request

from sdr.config import COMPANY, EXAMPLE_EMAIL_TOPIC, EXAMPLE_QUESTION
from sdr.bot import handle_button, handle_message
from sdr.doc_sync import drive_configured, sync_documents
from sdr.knowledge import get_index, summary
from sdr.telegram import register_webhook, send_telegram_message

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("server")

HELP_TEXT = (
    f"Hi! Ask me anything about {COMPANY}, e.g. \"{EXAMPLE_QUESTION}\"\n\n"
    "Or tell me who to email and what about, e.g.:\n"
    f"Send an email to jane@acme.com about {EXAMPLE_EMAIL_TOPIC}, funny tone, "
    "sign it as Head of Sales.\n\n"
    "I'll show you the draft first. Tap Send to send it, or tell me what to change.\n\n"
    "/docs lists the documents I know. /sync checks for new ones right now."
)


CHECK_DOCUMENTS_EVERY = 60  # seconds


async def watch_documents() -> None:
    """Every minute: pull new files from Drive, update the index, and tell you what changed."""
    while True:
        await asyncio.sleep(CHECK_DOCUMENTS_EVERY)
        try:
            changes = await sync_documents()
        except Exception:
            log.exception("Document check failed")
            continue
        if changes:
            send_telegram_message("📥 Documents updated:\n" + "\n".join(changes) + "\n\nI'll use the new version from now on.")


@asynccontextmanager
async def lifespan(app: FastAPI):
    webhook_url = os.getenv("TELEGRAM_WEBHOOK_URL", "").strip()
    if webhook_url:
        await asyncio.to_thread(register_webhook, webhook_url)
    else:
        log.warning("TELEGRAM_WEBHOOK_URL is not set, so Telegram won't send us messages")

    await sync_documents()  # build the index now, so the first question is fast (changes at startup aren't announced)
    log.info("Knowledge base ready (Google Drive sync: %s)", "on" if drive_configured() else "off")
    watcher = asyncio.create_task(watch_documents())
    yield
    watcher.cancel()


app = FastAPI(title=f"{COMPANY} SDR bot", lifespan=lifespan)

# Handle one thing at a time, so two emails or a double tap can't get mixed up.
work_lock = asyncio.Lock()
running_tasks: set[asyncio.Task] = set()  # keeps background tasks alive until they finish

# Telegram re-sends an update if we're slow to answer. Remember which ones we've handled.
handled_update_ids: set[int] = set()


async def run_safely(job) -> None:
    async with work_lock:
        try:
            await job
        except Exception as error:
            log.exception("Handler failed")
            send_telegram_message(f"❌ Something went wrong: {error}")


async def check_documents_now() -> None:
    send_telegram_message("🔄 Checking the documents...")
    changes = await sync_documents()
    send_telegram_message("📥 Documents updated:\n" + "\n".join(changes) if changes else "No changes. " + summary())


@app.post("/telegramwebhook")
async def telegram_webhook(request: Request) -> dict:
    update = await request.json()
    update_id = update.get("update_id")
    button = update.get("callback_query")
    message = update.get("message") or (button or {}).get("message") or {}
    chat_id = str((message.get("chat") or {}).get("id", ""))

    # Only your own chat can use the bot, so strangers can't make it send emails.
    if chat_id != os.getenv("TELEGRAM_CHAT_ID", "").strip():
        log.warning("Ignoring update from unknown chat %s", chat_id)
        return {"ok": True}

    if update_id in handled_update_ids:
        return {"ok": True}
    handled_update_ids.add(update_id)

    if button:
        job = handle_button(button.get("data", ""), button["id"], message["message_id"])
    else:
        text = (message.get("text") or "").strip()
        if not text:
            return {"ok": True}
        if text.startswith("/start"):
            send_telegram_message(HELP_TEXT)
            return {"ok": True}
        if text.startswith("/docs"):
            await get_index()
            send_telegram_message(summary())
            return {"ok": True}
        if text.startswith("/sync"):
            job = check_documents_now()
        else:
            job = handle_message(text)

    # Answer Telegram right away and do the slow work in the background.
    task = asyncio.create_task(run_safely(job))
    running_tasks.add(task)
    task.add_done_callback(running_tasks.discard)
    return {"ok": True}
