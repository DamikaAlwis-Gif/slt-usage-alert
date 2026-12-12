"""MySLT client: login, usage fetch with retries, and parsing the response into Buckets."""

import re
import time
from dataclasses import dataclass, replace
from datetime import date, datetime
from zoneinfo import ZoneInfo

import requests

BASE_URL = "https://omniscapp.slt.lk/slt/ext/api"
CLIENT_HEADER = "X-IBM-Client-Id"
TIMEOUT = 20  # seconds per request
RETRY_WAITS = (2, 4)  # seconds between the 3 attempts
MASK = "***"


class SltError(Exception):
    """MySLT gave a permanent failure (rejected login, isSuccess false, bad data).

    `response` is {"http_status": int, "body": parsed JSON or first 200 chars}, when there was one.
    `kind` is "login", "gateway", "timeout" or "unexpected" (Phase 4 D4).
    """

    def __init__(self, message, response=None, kind="unexpected"):
        super().__init__(message)
        self.response = response
        self.kind = kind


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
            kind = "timeout" if isinstance(exc, requests.Timeout) else "gateway"
        else:
            if not _is_gateway_fault(resp):
                return resp
            reason = f"gateway error, HTTP {resp.status_code}"
            kind = "gateway"
        if not waits:
            attempts = len(RETRY_WAITS) + 1
            raise SltUnavailable(f"{what}: MySLT unavailable after {attempts} attempts ({reason})",
                                 kind=kind)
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
    raise SltError(message, response=_raw(resp), kind="login")


def _read(session, client_id, token, subscriber_id, path, what, sleep):
    """GET one subscriber endpoint and return its JSON. Raises SltError unless isSuccess is true."""
    resp = _request(
        session, "GET", path, what=what, sleep=sleep,
        headers={CLIENT_HEADER: client_id, "Authorization": f"Bearer {token}"},
        params={"subscriberID": subscriber_id},
    )
    body = _json(resp)
    if body is None:
        raise SltError(f"{what} failed: response is not JSON (HTTP {resp.status_code})",
                       response=_raw(resp))
    if isinstance(body, dict) and body.get("isSuccess") is True:
        return body
    reason = _scrub(_reason(body) or "isSuccess is not true", [subscriber_id, token])
    raise SltError(f"{what} failed (HTTP {resp.status_code}): {reason}", response=_raw(resp))


def get_usage(session, client_id, token, subscriber_id, sleep=time.sleep):
    """Return the raw UsageSummary JSON."""
    return _read(session, client_id, token, subscriber_id, "/BBVAS/UsageSummary", "Usage read", sleep)


def get_vas_bundles(session, client_id, token, subscriber_id, sleep=time.sleep):
    """Return the raw add-ons (VAS bundles) JSON: one usageDetails line per add-on."""
    return _read(session, client_id, token, subscriber_id,
                 "/BBVAS/GetDashboardVASBundles", "Add-ons read", sleep)


def get_extra_gb(session, client_id, token, subscriber_id, sleep=time.sleep):
    """Return the raw Extra GB JSON: one usageDetails line per pack."""
    return _read(session, client_id, token, subscriber_id, "/BBVAS/ExtraGB", "Extra GB read", sleep)


MASK_KEYS = {"accessToken", "refreshToken", "user_id", "subscriberID", "subscriptionid"}
TOP_LEVEL_MASK_KEYS = {"name"}  # only at the top level: usageDetails[].name must survive
SUBSCRIBER_RE = re.compile(r"94\d{9}")


def mask(data, secrets):
    """Return a copy of data with identifiers replaced by "***"; numbers and labels are kept.

    secrets: values to hide wherever they appear (username, password, subscriber id).
    A 94XXXXXXXXX subscriber id is also hidden in its local 0XXXXXXXXX form.
    """
    needles = []
    for secret in secrets:
        if secret and len(secret) >= 4:
            needles.append(secret.lower())
            if re.fullmatch(r"94\d{9}", secret):
                needles.append("0" + secret[2:])

    def hide_string(value):
        lowered = value.lower()
        if SUBSCRIBER_RE.search(value) or any(n in lowered for n in needles):
            return MASK
        return value

    def walk(value, top):
        if isinstance(value, dict):
            out = {}
            for key, item in value.items():
                if item is not None and (key in MASK_KEYS or (top and key in TOP_LEVEL_MASK_KEYS)):
                    out[key] = MASK
                else:
                    out[key] = walk(item, False)
            return out
        if isinstance(value, list):
            return [walk(item, False) for item in value]
        if isinstance(value, str):
            return hide_string(value)
        return value

    return walk(data, True)


# --- parsing ------------------------------------------------------------------

GB_PER_UNIT = {"GB": 1.0, "MB": 1 / 1024}

# (key, label, dataBundle field) in display order. Main comes only from the "Standard" line
# (Phase 1 D16, Phase 3a D16); no night bucket is produced in v1.
SOURCES = (
    ("main", "Main", "my_package_summary"),
    ("extra_gb", "Extra GB", "extra_gb_data_summary"),
    ("addons", "Add-ons", "vas_data_summary"),
    ("bonus", "Bonus", "bonus_data_summary"),
)
MAIN_LINE = "standard"
ADDON_PREFIX = "addon:"   # one bucket per add-on: "addon:<name>" (Phase 3b D1)


@dataclass(frozen=True)
class Bucket:
    key: str
    label: str
    limit_gb: float
    used_gb: float
    renews: date | None = None   # add-ons only: the next renewal (Phase 3b D5)

    @property
    def remaining_gb(self):
        return max(self.limit_gb - self.used_gb, 0.0)

    @property
    def pct_used(self):
        return self.used_gb / self.limit_gb * 100


@dataclass(frozen=True)
class Usage:
    buckets: list
    expiry: str | None       # raw "31-Dec": identifies the billing cycle
    cycle_end: date | None
    reported_at: datetime | None = None   # when SLT measured the numbers (Phase 3a D15)
    addons_failed: bool = False           # the add-ons list could not be read (Phase 3b D6)


def _gb(value, unit, where):
    factor = GB_PER_UNIT.get(unit)
    if factor is None:
        raise SltError(f"Unknown volume_unit {unit!r} in {where}")
    try:
        return float(value) * factor
    except (TypeError, ValueError):
        raise SltError(f"Not a number: {value!r} in {where}") from None


def _bucket(key, label, obj, where):
    if obj is None:
        return None
    unit = obj.get("volume_unit")
    limit = _gb(obj.get("limit"), unit, where)
    used = _gb(obj.get("used"), unit, where)
    if limit <= 0:
        return None
    return Bucket(key, label, limit, used)


def _cycle_end(expiry, today):
    """Pick the year that puts DD-MMM closest to today."""
    candidates = []
    for year in (today.year - 1, today.year, today.year + 1):
        try:
            candidates.append(datetime.strptime(f"{expiry}-{year}", "%d-%b-%Y").date())
        except ValueError:
            continue  # e.g. 29-Feb in a non-leap year
    if not candidates:
        raise SltError(f"Unreadable expiry_date {expiry!r}")
    return min(candidates, key=lambda d: abs(d - today))


def parse(data, today):
    """Turn a UsageSummary response into a Usage (buckets + cycle end)."""
    bundle = data.get("dataBundle") if isinstance(data, dict) else None
    if not isinstance(bundle, dict):
        raise SltError("Usage response has no dataBundle")
    details = (bundle.get("my_package_info") or {}).get("usageDetails") or []

    buckets = []
    for key, label, field in SOURCES:
        obj, where = bundle.get(field), field
        if key == "main":
            obj = None  # only the Standard line; never the package total (Phase 3a D16)
            for i, line in enumerate(details):
                if str(line.get("name", "")).strip().lower() == MAIN_LINE:
                    obj, where = line, f"usageDetails[{i}]"
                    break
        bucket = _bucket(key, label, obj, where)
        if bucket:
            buckets.append(bucket)

    expiry = next((line["expiry_date"] for line in details if line.get("expiry_date")), None)
    reported = bundle.get("reported_time") or (bundle.get("my_package_info") or {}).get("reported_time")
    return Usage(buckets, expiry, _cycle_end(expiry, today) if expiry else None,
                 _reported_at(reported))


def _next_date(expiry, today):
    """DD-MMM as the next such date on or after today; None if unreadable (Phase 3b D5)."""
    if not isinstance(expiry, str) or not expiry.strip():
        return None
    for year in (today.year, today.year + 1):
        try:
            d = datetime.strptime(f"{expiry.strip()}-{year}", "%d-%b-%Y").date()
        except ValueError:
            continue
        if d >= today:
            return d
    return None


def parse_addons(data, today):
    """Turn a GetDashboardVASBundles reply into one Bucket per add-on (Phase 3b D1, D2, D5).

    Add-ons sharing a name are ordered by renewal date (unknown last); the 2nd is "<name> #2".
    """
    bundle = data.get("dataBundle") if isinstance(data, dict) else None
    if not isinstance(bundle, dict):
        raise SltError("Add-ons response has no dataBundle")
    details = bundle.get("usageDetails") or []
    if not isinstance(details, list):
        raise SltError("Add-ons response has no usageDetails list")

    groups = {}   # name -> [(renews, bucket)], names in SLT's order
    for i, line in enumerate(details):
        if not isinstance(line, dict):
            continue
        name = str(line.get("name") or "").strip() or "Add-on"
        if line.get("limit") is None:
            continue
        bucket = _bucket("addon", name, line, f"usageDetails[{i}]")
        if bucket:
            groups.setdefault(name, []).append((_next_date(line.get("expiry_date"), today), bucket))

    buckets = []
    for name, items in groups.items():
        items.sort(key=lambda item: (item[0] is None, item[0] or date.min))
        for n, (renews, bucket) in enumerate(items, start=1):
            label = name if n == 1 else f"{name} #{n}"
            buckets.append(Bucket(ADDON_PREFIX + label, label, bucket.limit_gb, bucket.used_gb, renews))
    return buckets


def with_addons(usage, addons):
    """Usage with the add-ons total replaced by the named add-ons, in its place (Phase 3b D1)."""
    keys = [b.key for b in usage.buckets]
    if "addons" in keys:
        at = keys.index("addons")
        buckets = usage.buckets[:at] + list(addons) + usage.buckets[at + 1:]
    else:
        buckets = list(usage.buckets) + list(addons)
    return replace(usage, buckets=buckets)


REPORTED_FORMATS = ("%d-%b-%Y %I:%M %p", "%Y-%m-%dT%H:%M:%S")
LOCAL_TZ = ZoneInfo("Asia/Colombo")  # MySLT times carry no zone (tech-stack.md)


def _reported_at(value):
    """Parse reported_time ("06-Dec-2026 08:06 PM" or "2026-12-12T07:53:00"); None if unreadable."""
    if not isinstance(value, str):
        return None
    for fmt in REPORTED_FORMATS:
        try:
            return datetime.strptime(value.strip(), fmt).replace(tzinfo=LOCAL_TZ)
        except ValueError:
            continue
    return None
