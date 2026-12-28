"""Progress messages and a small wrapper around the Telegram Bot API."""

import logging
import os

import requests

log = logging.getLogger(__name__)


def _api_url(method: str) -> str | None:
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    return f"https://api.telegram.org/bot{token}/{method}" if token else None


def send_telegram_message(text: str, buttons: list[tuple[str, str]] | None = None) -> None:
    """Send a message to your chat (TELEGRAM_CHAT_ID). Does nothing if Telegram isn't set up.

    buttons is an optional row of (label, data) pairs shown under the message.
    Pressing one sends us a callback with that data.
    """
    url = _api_url("sendMessage")
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    if not url or not chat_id:
        return
    payload = {"chat_id": chat_id, "text": text[:4000]}
    if buttons:
        payload["reply_markup"] = {"inline_keyboard": [[{"text": label, "callback_data": data} for label, data in buttons]]}
    try:
        response = requests.post(url, json=payload, timeout=15)
        if not response.json().get("ok"):
            log.warning("Telegram sendMessage failed: %s", response.text[:300])
    except requests.RequestException as error:
        log.warning("Telegram sendMessage failed: %s", error)


def acknowledge_button(callback_id: str, message_id: int) -> None:
    """Stop the button's loading spinner and remove the buttons, so an old message can't be pressed again."""
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    for method, payload in [
        ("answerCallbackQuery", {"callback_query_id": callback_id}),
        ("editMessageReplyMarkup", {"chat_id": chat_id, "message_id": message_id, "reply_markup": {"inline_keyboard": []}}),
    ]:
        url = _api_url(method)
        if url:
            try:
                requests.post(url, json=payload, timeout=15)
            except requests.RequestException as error:
                log.warning("Telegram %s failed: %s", method, error)


def log_step(step: str) -> None:
    """Show a progress step in the terminal and in Telegram."""
    print(step, flush=True)
    send_telegram_message(step)


def register_webhook(webhook_url: str) -> None:
    """Tell Telegram where to send new messages for our bot.

    drop_pending_updates skips messages that piled up while the server was down,
    so a restart doesn't trigger a burst of emails.
    """
    url = _api_url("setWebhook")
    if not url:
        log.warning("TELEGRAM_BOT_TOKEN is not set, skipping webhook registration")
        return
    response = requests.get(
        url, params={"url": webhook_url, "drop_pending_updates": True}, timeout=20
    )
    if response.json().get("ok"):
        log.info("Telegram webhook set to %s", webhook_url)
    else:
        log.error("Telegram setWebhook failed: %s", response.text[:300])
