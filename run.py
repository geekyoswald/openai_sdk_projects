"""Send one email from the terminal.

    python run.py                                     # uses DEFAULT_MESSAGE
    python run.py "Email jane@acme.com about ..."     # your own request
"""

import asyncio
import json
import logging
import sys

from sdr.pipeline import run_pipeline

DEFAULT_MESSAGE = (
    "Send an email to geekyoswald@gmail.com about our helpdesk for small support teams."
)

if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING)
    message = " ".join(sys.argv[1:]) or DEFAULT_MESSAGE
    result = asyncio.run(run_pipeline(message))
    print(json.dumps(result, indent=2, ensure_ascii=False))
