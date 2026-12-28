"""What the bot does with each Telegram message or button press.

The rules for sending live here, in plain code, not in an agent:
  - a new request only makes a DRAFT, which is shown to you with Send / Change / Cancel buttons
  - the email is sent only when you approve it (button or the word "go")
  - while a draft is waiting, a small router decides if a message is feedback (the email is rewritten), a question
    or small talk (answered, and the draft stays waiting), or a new email request (told to finish the waiting draft first)
"""

import re
import uuid

from agents import Runner

from sdr import memory, pending
from sdr.knowledge_agent import answer_question, message_router
from sdr.pipeline import draft_email, email_to_text, redraft_email, send_draft
from sdr.telegram import acknowledge_button, send_telegram_message

MAX_REVISIONS = 5
APPROVE_WORDS = {"go", "send", "yes", "y", "ok", "okay", "approve", "approved", "send it", "looks good", "lgtm"}
CANCEL_WORDS = {"cancel", "stop", "discard", "/cancel"}


def show_draft(draft: dict, revisions: int) -> None:
    """Save the draft as 'waiting for approval' and show it with buttons."""
    draft_id = uuid.uuid4().hex[:8]
    pending.save({"id": draft_id, "draft": draft, "revisions": revisions})
    note = f" (version {revisions + 1})" if revisions else ""
    send_telegram_message(
        f"📝 Draft ready for your approval{note}\n\n"
        f"To: {draft['recipient_email']}\n"
        f"Subject: {draft['subject']}\n\n"
        f"{email_to_text(draft['html_body'])}\n\n"
        "Nothing has been sent yet. Tap Send, or just tell me what to change.",
        buttons=[("✅ Send", f"send:{draft_id}"), ("✏️ Change", f"change:{draft_id}"), ("❌ Cancel", f"cancel:{draft_id}")],
    )


def approve(state: dict) -> None:
    # Clear first, so pressing Send twice can never send the email twice.
    pending.clear()
    result = send_draft(state["draft"])
    if result["sent"]:
        send_telegram_message(f"🎉 Sent to {result['recipient_email']}\nSubject: {result['subject']}")
    else:
        pending.save(state)  # keep the draft so you can try again
        send_telegram_message("The email was not sent. The draft is still waiting, so you can tap Send again.")


def cancel() -> None:
    pending.clear()
    send_telegram_message("❌ Cancelled. Nothing was sent.")


async def revise(state: dict, feedback: str) -> None:
    feedback = re.sub(r"^(no|nope|nah)\b[\s,.!:;-]*", "", feedback, flags=re.I).strip()
    if not feedback:
        send_telegram_message("✏️ What should I change?")
        return
    if state["revisions"] >= MAX_REVISIONS:
        send_telegram_message(f"That's already {MAX_REVISIONS} rewrites. Tap Send, or Cancel and start again.")
        return
    result = await redraft_email(state["draft"], feedback)
    if result["ok"]:
        show_draft(result["draft"], state["revisions"] + 1)
    else:
        send_telegram_message("I couldn't rewrite it. The earlier draft is still waiting.")


async def classify(text: str, history: str, waiting_recipient: str | None) -> str:
    """Ask the router whether the message is a new email, a question, or feedback on the waiting draft."""
    note = f"\n\nA draft email to {waiting_recipient} is waiting for the user's approval." if waiting_recipient else ""
    route = await Runner.run(message_router, f"Recent conversation:\n{history}{note}\n\nNew message: {text}")
    kind = route.final_output.kind
    return "question" if kind == "feedback" and not waiting_recipient else kind


async def answer(text: str, history: str, reminder: str = "") -> None:
    reply = await answer_question(text, history)
    memory.remember("Assistant", reply)
    send_telegram_message(reply + reminder)


async def handle_message(text: str) -> None:
    state = pending.load()
    history = memory.recent_chat()

    if state:  # a draft is waiting
        word = text.lower().strip(" .!")
        if word in APPROVE_WORDS:
            return approve(state)
        if word in CANCEL_WORDS:
            return cancel()
        if word in {"no", "nope", "nah"}:
            return await revise(state, text)  # asks what to change

        recipient = state["draft"]["recipient_email"]
        kind = await classify(text, history, recipient)
        memory.remember("User", text)
        if kind == "feedback":
            return await revise(state, text)
        if kind == "email":
            send_telegram_message(f"A draft to {recipient} is still waiting. Tap Send or Cancel on it first, then ask again.")
            return
        # a question or small talk: answer it and leave the draft alone
        return await answer(text, history, reminder=f"\n\n(Your draft to {recipient} is still waiting. Tap Send, Change or Cancel above.)")

    kind = await classify(text, history, None)
    memory.remember("User", text)
    if kind == "question":
        return await answer(text, history)

    result = await draft_email(text, history)
    if result["ok"]:
        memory.remember("Assistant", f"Drafted an email to {result['draft']['recipient_email']}: {result['draft']['subject']}")
        show_draft(result["draft"], revisions=0)


async def handle_button(data: str, callback_id: str, message_id: int) -> None:
    acknowledge_button(callback_id, message_id)
    action, _, draft_id = data.partition(":")
    state = pending.load()
    if not state or state["id"] != draft_id:
        send_telegram_message("That draft is no longer waiting (already handled or expired).")
        return
    if action == "send":
        approve(state)
    elif action == "cancel":
        cancel()
    elif action == "change":
        send_telegram_message("✏️ Tell me what to change, and I'll rewrite it.")
