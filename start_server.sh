#!/usr/bin/env bash
# Start the Telegram bot server on port 8000. Stop it with Ctrl+C.

cd "$(dirname "$0")"
.venv/bin/uvicorn server:app --host 0.0.0.0 --port 8000
