"""MySLT client: login, usage fetch with retries, and parsing the response into Buckets."""

import time

import requests

BASE_URL = "https://omniscapp.slt.lk/slt/ext/api"
CLIENT_HEADER = "X-IBM-Client-Id"
TIMEOUT = 20  # seconds per request
RETRY_WAITS = (2, 4)  # seconds between the 3 attempts
MASK = "***"


class SltError(Exception):
    """MySLT gave a permanent failure (rejected login, isSuccess false, bad data).

    `response` is {"http_status": int, "body": parsed JSON or first 200 chars}, when there was one.
    """

    def __init__(self, message, response=None):
        super().__init__(message)
        self.response = response


class SltUnavailable(SltError):
    """MySLT could not be reached after every retry: skip this run."""


def _json(resp):
    try:
        return resp.json()
    except ValueError:
        return None


def _raw(resp):
    body = _json(resp)
    return {"http_status": resp.status_code, "body": body if body is not None else resp.text[:200]}


def _is_gateway_fault(resp):
    if resp.status_code >= 500:
        return True
    body = _json(resp)
    return isinstance(body, dict) and str(body.get("httpCode", "")).startswith("5")


def _scrub(text, secrets):
    """Replace every secret value inside text with the mask."""
    for secret in secrets:
        if secret:
            text = text.replace(secret, MASK)
    return text


def _request(session, method, path, *, what, sleep, **kwargs):
    """Send one request, retrying gateway faults, timeouts and connection errors."""
    waits = list(RETRY_WAITS)
    while True:
        try:
            resp = session.request(method, BASE_URL + path, timeout=TIMEOUT, **kwargs)
        except (requests.Timeout, requests.ConnectionError) as exc:
            reason = type(exc).__name__
        else:
            if not _is_gateway_fault(resp):
                return resp
            reason = f"gateway error, HTTP {resp.status_code}"
        if not waits:
            attempts = len(RETRY_WAITS) + 1
            raise SltUnavailable(f"{what}: MySLT unavailable after {attempts} attempts ({reason})")
        sleep(waits.pop(0))


def _reason(body):
    if isinstance(body, dict):
        for key in ("errorMessege", "errorMessage", "message"):
            if body.get(key):
                return str(body[key])
    return None


def login(session, client_id, username, password, sleep=time.sleep):
    """Log in and return the access token. Raises SltError / SltUnavailable."""
    resp = _request(
        session, "POST", "/Account/Login", what="Login", sleep=sleep,
        headers={CLIENT_HEADER: client_id},
        data={"username": username, "password": password, "channelID": "WEB"},
    )
    body = _json(resp)
    token = body.get("accessToken") if isinstance(body, dict) else None
    if resp.status_code < 300 and token:
        return token
    message = f"Login rejected (HTTP {resp.status_code})"
    reason = _reason(body)
    if reason:
        message += ": " + _scrub(reason, [username, password])
    raise SltError(message, response=_raw(resp))


def get_usage(session, client_id, token, subscriber_id, sleep=time.sleep):
    """Return the raw UsageSummary JSON. Raises SltError unless isSuccess is true."""
    resp = _request(
        session, "GET", "/BBVAS/UsageSummary", what="Usage read", sleep=sleep,
        headers={CLIENT_HEADER: client_id, "Authorization": f"Bearer {token}"},
        params={"subscriberID": subscriber_id},
    )
    body = _json(resp)
    if body is None:
        raise SltError(f"Usage read failed: response is not JSON (HTTP {resp.status_code})",
                       response=_raw(resp))
    if isinstance(body, dict) and body.get("isSuccess") is True:
        return body
    reason = _scrub(_reason(body) or "isSuccess is not true", [subscriber_id, token])
    raise SltError(f"Usage read failed (HTTP {resp.status_code}): {reason}", response=_raw(resp))
