"""Telegram Bot API: send one text message, raise if the response is not ok."""

import time

import requests

API_URL = "https://api.telegram.org/bot{token}/sendMessage"
TIMEOUT = 20          # seconds per request
WAITS = (2, 4)        # seconds between attempts: 3 attempts in all


class TelegramError(Exception):
    """The message was not delivered. The text never contains the bot token."""


def _scrub(text, token):
    return str(text).replace(token, "***") if token else str(text)


def _json(resp):
    try:
        return resp.json()
    except ValueError:
        return None


def _failure(resp):
    body = _json(resp)
    reason = body.get("description") if isinstance(body, dict) else None
    return f"HTTP {resp.status_code} {reason}" if reason else f"HTTP {resp.status_code}"


def send(session, token, chat_id, text, sleep=time.sleep):
    """Send text as a plain message. Retries 5xx, timeouts and connection errors."""
    url = API_URL.format(token=token)
    payload = {"chat_id": chat_id, "text": text}
    error = None
    for attempt in range(len(WAITS) + 1):
        if attempt:
            sleep(WAITS[attempt - 1])
        try:
            resp = session.request("POST", url, json=payload, timeout=TIMEOUT)
        except (requests.Timeout, requests.ConnectionError) as exc:
            error = f"{type(exc).__name__}: {exc}"
            continue
        if resp.status_code >= 500:
            error = _failure(resp)
            continue
        body = _json(resp)
        if resp.status_code == 200 and isinstance(body, dict) and body.get("ok") is True:
            return
        if resp.status_code == 200:
            reason = body.get("description") if isinstance(body, dict) else "not a Telegram reply"
            error = f"HTTP 200 {reason or 'ok is not true'}"
        else:
            error = _failure(resp)
        break  # 4xx / ok:false: retrying will not help
    raise TelegramError(_scrub(f"Telegram send failed: {error}", token)) from None
