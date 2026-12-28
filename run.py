import asyncio
import json
import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env", override=True)

USAGE = 'Usage: python run.py "Send an email to someone@example.com about our SOC2 readiness tool."'


async def main():
    # Natural-language request: parser extracts recipient_email + brief for the SDR chain.
    message = " ".join(sys.argv[1:]).strip()
    if not message:
        sys.exit(USAGE)

    from telegram_util import configure_complai_logging

    configure_complai_logging()
    from pipeline import run_sdr_pipeline

    result = await run_sdr_pipeline(message)
    print(json.dumps(result, indent=2, default=str))


if __name__ == "__main__":
    asyncio.run(main())
