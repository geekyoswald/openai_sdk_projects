# AI sales assistant

An AI sales assistant built with the [OpenAI Agents SDK](https://github.com/openai/openai-agents-python).
You describe an email in plain English, and a small team of agents writes it, reviews it and sends it.

```
"Send an email to jane@acme.com about our helpdesk for online shops, friendly tone"
```

Quillport is a made-up helpdesk product that the emails are about.

## How it works

```mermaid
flowchart TD
    U(["📱 You in Telegram"])
    DOCS[("📁 Google Drive folder<br/>or knowledge/ folder")]
    KB[("📚 Knowledge base<br/>chunks + embeddings")]
    DOCS -- "checked every minute<br/>only changed passages re-embedded" --> KB

    U --> RT{"Message router<br/>question or email?"}
    RT -- question --> QA["📚 Knowledge assistant<br/>searches the documents"]
    KB -.-> QA
    QA --> ANS(["💬 Answer + source file"])

    RT -- email --> P["🧠 Request parser · gpt-4o-mini<br/>recipient · sign-off · brief"]
    P --> V{"Valid email?<br/>(plain code)"}
    V -- no --> X1(["❌ Stop: no valid email"])
    V -- yes --> G{"🛡️ Guardrail · gpt-4.1-mini<br/>signing as a real person?"}
    G -- "yes, e.g. Satya Nadella" --> X2(["🛑 Blocked, nothing sent"])
    G -- "no, e.g. Head of Sales" --> SM

    subgraph SALES["Sales manager · gpt-4.1-mini (orchestrator, calls agents as tools)"]
        SM["📋 Read the style in the brief<br/><i>no style given → call all three writers</i>"]
        SM -- formal --> F["✍️ Formal writer"]
        SM -- "funny / friendly" --> FR["✍️ Friendly writer"]
        SM -- short --> S["✍️ Short writer"]
        F & FR & S --> PICK["🏆 Pick the best draft"]
        PICK --> R{"🧪 Reviewer · gpt-4.1-mini<br/>checks every claim against the documents"}
        R -- "no (1st review)" --> RW["🔁 Same writer rewrites<br/>using the feedback"]
        RW --> R
    end

    KB -. "facts for the writers,<br/>sources for the reviewer" .-> SALES
    R -- "yes (2nd review always approves)" --> H

    subgraph EMAIL["Email agent · gpt-4o-mini (after handoff)"]
        H["🤝 Handoff"] --> SUB["Subject writer"]
        H --> HTML["HTML formatter"]
        SUB & HTML --> FE["FinalEmail {subject, html_body}"]
    end

    FE --> C{"Is it a FinalEmail?<br/>(plain code)"}
    C -- no --> X3(["⚠️ Stop: no final email"])
    C -- yes --> D["📝 Draft shown in Telegram<br/><b>nothing is sent yet</b>"]
    D --> HU{"👤 Your decision<br/>(buttons or typing)"}
    HU -- "✅ Send / go" --> SG["📤 SendGrid sends the email<br/>(plain code, once)"]
    HU -- "✏️ Change + your feedback" --> RWF(["↩️ Back to the sales manager<br/>with your feedback, then a new draft"])
    HU -- "❌ Cancel" --> X4(["Nothing sent"])
    SG --> DONE(["✅ Email in the inbox"])

    classDef stop fill:#fde2e2,stroke:#d9534f,color:#000
    classDef code fill:#e8f0fe,stroke:#4a7bd0,color:#000
    classDef writer fill:#e6f4ea,stroke:#34a853,color:#000
    classDef human fill:#fff4d6,stroke:#d9a400,color:#000
    class X1,X2,X3,X4 stop
    class RWF human
    class V,C,SG code
    class F,FR,S,RW writer
    class D,HU human
```

**Colours:** 🟩 writer agents (DeepSeek) · 🟦 plain Python code · 🟨 you approve · 🟥 where a run stops. Every ✍️ 🏆 🧪 📤 step is also posted to Telegram as it happens.

### How a Telegram message reaches the code

```mermaid
sequenceDiagram
    participant You as 📱 You
    participant TG as Telegram
    participant NG as ngrok
    participant S as server.py (FastAPI)
    participant AI as Agents (draft_email)
    participant SG as SendGrid

    Note over S,TG: On startup: setWebhook(ngrok URL + /telegramwebhook)
    You->>TG: "Email jane@acme.com about..."
    TG->>NG: POST /telegramwebhook
    NG->>S: forwards to localhost:8000
    S->>S: your chat? duplicate?
    S-->>TG: 200 OK right away
    S->>AI: handle_message(text) in the background
    AI-->>TG: progress via sendMessage (📚 ✍️ 🏆 🧪 ...)
    AI-->>You: 📝 draft + Send / Change / Cancel (nothing sent yet)
    You->>TG: tap ✅ Send
    TG->>NG: POST callback_query
    NG->>S: forwards
    S->>SG: send_email(subject, html), only now
    SG-->>You: 📧 email delivered
```

- **RAG over your documents**: documents in `knowledge/` (or a Google Drive folder) are split into passages and embedded. Writers get the passages that match the brief, the reviewer checks every claim against them, and you can ask questions in Telegram. Add, edit or delete a document and the bot announces it and uses the new version from then on.
- **Human in the loop**: the agents only make a draft. It is shown in Telegram with Send / Change / Cancel buttons. Only your approval sends the email. While a draft waits, feedback rewrites it, and you can still ask questions or chat without losing the draft.
- **Agents as tools**: the sales manager calls the writers and the reviewer like functions and gets their answers back. Each tool posts a progress line ("✍️ Friendly writer is drafting…").
- **Models**: `gpt-4.1-mini` for the sales manager and guardrail (they make decisions), `gpt-4o-mini` for the simple agents, DeepSeek for the writers.
- **Sign-off**: "sign it as Head of Sales" ends the email with that. With no sender given it signs as "The Quillport team", so no `[Your name]` placeholders.
- **Writer choice**: the sales manager reads the style in the brief (formal, funny, short...) and calls only the matching writer, or all three if no style is given.
- **Handoff**: once a draft is approved, the sales manager passes control to the email agent.
- **Structured output**: the parser and reviewer return Pydantic models instead of free text.
- **Agents write, code sends**: the email agent only returns the subject and HTML. `pipeline.py` sends it once, to the address the parser found, so an LLM can never send twice or to someone else.
- **Step limit**: `max_turns` stops the run if the agents loop.
- **Guardrail (always on)**: before the sales manager starts, a checker blocks requests to send as a named real person. Job titles like "Head of Sales" are allowed.
- **Bot commands**: `/start` help, `/docs` list the documents, `/sync` check for new documents now.
- **Progress**: every step is printed and, if set up, sent to your Telegram chat. Only that chat can use the bot.
- **Tracing**: each run shows up in the OpenAI Traces dashboard as "Automated SDR".

## Project layout

```
run.py                  send one email from the terminal
server.py               Telegram bot server (FastAPI)
notebooks/
  walkthrough.ipynb     runs each agent on its own, step by step
sdr/
  pipeline.py           runs the whole flow
  parser_agent.py       request parser
  sales_manager.py      sales manager + guardrail
  writer_agents.py      the three writers
  reviewer_agent.py     reviewer + review_draft tool
  email_agent.py        subject line + HTML
  config.py             settings and models
  sendgrid_client.py    sends the email
  telegram.py           progress messages + Telegram API
setup.sh                create .venv and install packages
start_server.sh         start the bot server
```

## Setup

```bash
./setup.sh
```

Then fill in `.env`:

| Key | Where to get it |
|---|---|
| `OPENAI_API_KEY` | platform.openai.com → API keys |
| `DEEPSEEK_API_KEY` | platform.deepseek.com → API keys |
| `SENDGRID_API_KEY` | SendGrid → Settings → API Keys |
| `SENDGRID_FROM_EMAIL` | an address verified in SendGrid → Settings → Sender Authentication |

## Run from the terminal

```bash
.venv/bin/python run.py "Send an email to you@example.com about our helpdesk"
```

## Step-by-step notebook

`notebooks/walkthrough.ipynb` runs each agent separately (parser, writers, reviewer, guardrail,
subject/HTML), shows how the agents are connected, then does a full run and prints every tool call
and handoff in order. Only the last step sends a real email.

```bash
.venv/bin/jupyter notebook notebooks/walkthrough.ipynb
```

## Run the Telegram bot

1. Create a bot with @BotFather and put the token in `TELEGRAM_BOT_TOKEN`.
2. Expose port 8000 to the internet: `ngrok http 8000`.
3. Set `TELEGRAM_WEBHOOK_URL=https://<ngrok-address>/telegramwebhook`.
4. Start the server: `./start_server.sh`.
5. Message your bot.

The server registers the webhook with Telegram when it starts, so restart it whenever the ngrok address changes.
