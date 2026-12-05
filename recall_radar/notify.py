"""Send messages to Telegram through the Bot API.

The bot token and chat id come only from environment variables
(TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID), set as GitHub Actions secrets. The
token is part of the request URL, so errors are reported without the URL.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

LIMIT = 4000  # Telegram allows 4096 characters per message


def configured() -> bool:
    return bool(os.environ.get("TELEGRAM_BOT_TOKEN") and os.environ.get("TELEGRAM_CHAT_ID"))


def send_telegram(text: str) -> None:
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "")
    if not token or not chat_id:
        raise RuntimeError("TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID must be set")
    if len(text) > LIMIT:
        text = text[: LIMIT - 1] + "…"
    body = json.dumps({"chat_id": chat_id, "text": text, "parse_mode": "HTML",
                       "disable_web_page_preview": True}).encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{token}/sendMessage", data=body,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            resp.read()
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:300]
        raise RuntimeError(f"Telegram refused the message (HTTP {e.code}): {detail}") from None
    except urllib.error.URLError as e:
        raise RuntimeError(f"could not reach Telegram: {e.reason}") from None


def print_message(text: str) -> None:
    """Stand-in for Telegram on dry runs."""
    print("\n----- message -----\n" + text + "\n-------------------\n")
