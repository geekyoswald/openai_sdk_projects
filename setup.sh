#!/usr/bin/env bash
# Create the virtual environment and install dependencies. Run once.
set -euo pipefail
cd "$(dirname "$0")"

# Ubuntu/EC2 needs the python3-venv package before we can make a venv.
if command -v apt-get >/dev/null && ! python3 -m venv --help >/dev/null 2>&1; then
  sudo apt-get update -qq && sudo apt-get install -y python3-venv python3-pip
fi

[[ -d .venv ]] || python3 -m venv .venv
.venv/bin/pip install --upgrade pip -q
.venv/bin/pip install -r requirements.txt -q

[[ -f .env ]] || { cp .env.example .env; echo "Created .env, add your API keys to it."; }
echo "Setup done."
