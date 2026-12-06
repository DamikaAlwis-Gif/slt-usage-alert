# Phase 1: Read SLT data — Requirements

Branch: `phase-1-read-slt-data` · Roadmap items: 1.1, 1.2, 1.3, 1.4

## Context

Phase 0 left a package skeleton, `.env` loading in `main.py` and an agreed design for every
message. Nothing talks to MySLT yet. Phase 1 makes `slt.py` log in, fetch the usage summary,
dump it (masked) for inspection, and turn it into `Bucket`s plus a cycle end date. That is the
data Phase 2 (summary message) and Phase 3 (rules) are built on, and the real dump settles the
one open question from Phase 0: where night data lives.

Guidance: `specs/mission.md` (own account only, fail loud not noisy, simple over clever),
`specs/tech-stack.md` (MySLT API and its quirks; `requests` only, `pytest` dev only),
`specs/architecture.md` (`slt.py` boundaries, `Bucket` data model, bucket source table,
failure handling), `specs/message-formats.md` (how `Bucket` fields are used: clamping, MB→GB,
`limit_gb == 0` treated as missing, cycle end date).

Reference for the API: [myslt-alerts docs/myslt-api.md](https://github.com/ri7in/myslt-alerts/blob/main/docs/myslt-api.md).
Notable from it: `expiry_date` lives in `my_package_info.usageDetails[]`, not in the bucket
objects; only `GB` has been observed; night data, bad-credential responses and populated
`free_data_summary` / `extra_gb_data_summary` have never been observed.

## Scope

### In

1. **1.1 Login**
   - `slt.login(session, client_id, username, password, sleep=time.sleep) -> str` (access token).
   - `POST /Account/Login`, form `username`, `password`, `channelID=WEB`, header `X-IBM-Client-Id`.
   - Shared retry helper for both calls (D5); `SltError` / `SltUnavailable` exceptions (D6).
2. **1.2 Usage fetch**
   - `slt.get_usage(session, client_id, token, subscriber_id, sleep=time.sleep) -> dict` (raw JSON).
   - `GET /BBVAS/UsageSummary?subscriberID=…` with `Authorization: Bearer …`; raises unless
     `isSuccess` is `true` (D8).
3. **1.3 Raw dump**
   - `python -m slt_alert.main --dump`: logs in, fetches, prints the masked usage JSON
     (indented, keys in API order) to stdout. Needs only the four SLT variables (D9).
   - `slt.mask(data, secrets) -> data` (D10).
   - One real run; masked output saved as `tests/fixtures/usage_real.json`, with the numbers
     the MySLT app showed at the same time noted (D17).
   - A rejected-login response saved as `tests/fixtures/login_rejected.json` (D11).
   - **Main / night mapping** recorded here as D16 from what the real dump shows.
4. **1.4 Parse buckets**
   - `Bucket(key, label, limit_gb, used_gb)` frozen dataclass with derived `remaining_gb`
     and `pct_used` (D12).
   - `slt.parse(data, today) -> Usage(buckets, expiry, cycle_end)` (D13–D16).
   - Tests against `usage_real.json` plus variants built from it in the tests (null bucket,
     MB unit, unknown unit, limit 0, missing `expiry_date`, Dec→Jan rollover).
   - A guard test that fails if any fixture contains personal identifiers (D17).

### Out

- Hourly-run failure behaviour (exit 0 on a skipped run, health alert): Phase 2 wiring and 4.3.
- Filtering buckets by `config.yaml` `buckets:` and any rounding for display: Phase 2 (2.2).
- `--now`, `--dry-run`, state, rules: Phases 2–3.
- Other MySLT endpoints (VAS bundles, bills): "Later".
- Token refresh: there is no known endpoint; every run logs in fresh.

## Decisions

| # | Decision | Why |
| --- | --- | --- |
| D1 | One branch and spec folder for the phase; **one commit per roadmap item** (1.1, 1.2, 1.3, 1.4). | User's choice: each item is easy to review and revert. |
| D2 | **Tests first** for every group. | User's choice; matches Phase 0. |
| D3 | HTTP goes through a `requests.Session` passed in; `sleep` is passed in too. Tests use a small hand-written fake session and a no-op sleep. No new dev dependencies (`responses`, `requests-mock`). | Tech stack: `pytest` only. Tests run instantly and never touch the network. |
| D4 | Every request has a 20 s timeout. | A hung gateway must not eat the Actions minutes budget. |
| D5 | Retry: at most **3 attempts**, waiting **2 s then 4 s**, only on HTTP 5xx, a body `httpCode` starting with `5` (the `"URL Open error"` envelope), `requests.Timeout` or `requests.ConnectionError`. Nothing else is retried. | architecture.md; the reference doc advises against retrying bad credentials (lockout risk). |
| D6 | Two exceptions in `slt.py`: `SltError` (permanent: rejected login, `isSuccess` false, bad data) and `SltUnavailable(SltError)` (retries used up). Messages name the call and the reason, never a secret value. | Phase 2/4 must tell "skip this run" from "something is wrong"; logs are visible in Actions. |
| D7 | Login is rejected (`SltError`, no retry) on HTTP 4xx, or a 2xx without a non-empty `accessToken`. The message includes SLT's own reason when present (`errorMessege` / `errorMessage` / `message`), masked. Fresh login every run. | Confirmed by the D11 capture: wrong credentials give **HTTP 401 with an empty body**. |
| D8 | `get_usage` returns the raw dict; raises `SltError("Usage read failed: <errorMessege>")` unless `isSuccess is True`. A non-JSON body is also an `SltError`. | tech-stack.md: check `isSuccess`, not just the status. |
| D9 | `--dump` requires only `SLT_USERNAME`, `SLT_PASSWORD`, `SLT_SUBSCRIBER_ID`, `SLT_CLIENT_ID`. A run without flags still requires all six. | User's choice: the dump works before the Telegram bot exists. |
| D10 | Masking replaces values with `"***"`: keys `accessToken`, `refreshToken`, `user_id`, `subscriberID`, top-level `name`; any string containing the subscriber id (`94…` or local `0…` form), the username or the password; any `94\d{9}` pattern. **Package name and all numbers are kept.** `name` inside `usageDetails` is kept (it identifies the night line). | User's choice: identifiers only; a realistic fixture. |
| D11 | If login is rejected during `--dump`, the masked raw login response (or, if not JSON, the status and first 200 chars) is printed to stdout before exiting 1. The capture happened naturally: the first real run had wrong credentials in `.env` and produced `login_rejected.json` (`401`, empty body), so the deliberate wrong-password run was **not** done. | User's choice: learn SLT's real failure response. A genuine failure gave the same data without a second bad login. |
| D12 | `Bucket` is a frozen dataclass in `slt.py`. `remaining_gb = max(limit_gb − used_gb, 0)`; `pct_used = used_gb / limit_gb × 100`, unrounded. Display rounding lives in the message code. | architecture.md data model; message-formats.md clamping and rounding. |
| D13 | Units: `GB` as is; `MB` ÷ 1024; any other `volume_unit`, or a `limit`/`used` that is not a number, raises `SltError("Unknown volume_unit 'KB' in vas_data_summary")`. | User's choice: fail loudly. 1024 matches how SLT's app shows MB packs; to be confirmed if an MB bucket is ever seen. |
| D14 | A bucket object that is `null` or has `limit_gb == 0` is skipped. Buckets come out in the order `main, night, extra_gb, addons, bonus`. | architecture.md ("null buckets are skipped"); message-formats.md treats limit 0 as missing. |
| D15 | Cycle end: `expiry_date` from the first `my_package_info.usageDetails[]` entry that has one. The raw string (`"31-Dec"`) is kept as `Usage.expiry` (the state's `cycle` key); `Usage.cycle_end` is a `date` whose year is the one that puts it **closest to `today`** (`"05-Jan"` read on 2026-12-20 → 2027-01-05; `"31-Dec"` read on 2027-01-01 → 2026-12-31). Missing → both `None`. | No year in the API; "closest" survives both the rollover and a stale reading. |
| D16 | **Main = the `usageDetails` line named `Standard`** (40 GB anytime on WEB FAMILY PLUS), falling back to `my_package_summary` if there is no such line. **No night bucket** is produced. `my_package_summary` (100 GB) is the Total line "Standard + Free"; the 60 GB Free part is not tracked. `free_data_summary` (limit 0.0) is skipped by D14. | Decided on the real dump (2026-12-06), user's choice. Main must track the allowance that runs out first; the Total hides it. |
| D17 | `usage_real.json` is the masked real dump. Its parse test asserts the exact numbers the MySLT app showed at dump time (recorded in a comment with the date). `tests/test_fixtures.py` fails if any file in `tests/fixtures/` contains a `94\d{9}` or `0\d{9}` number, an email address, or a JWT-like token (`eyJ…`), and, when a local `.env` exists, any of its SLT values. | User's choice: automated guard plus a read-through; comparing with the app catches unit and mapping mistakes. |
| D18 | `--dump` exits 1 with `Dump failed: <reason>` on stderr for any `SltError`. | It is a manual tool, so fail loud. The hourly run's exit-0 behaviour is Phase 2/4. |

## Data shapes

```python
@dataclass(frozen=True)
class Bucket:
    key: str        # main | night | extra_gb | addons | bonus
    label: str      # Main | Night | Extra GB | Add-ons | Bonus
    limit_gb: float
    used_gb: float
    # remaining_gb, pct_used: properties (D12)

@dataclass(frozen=True)
class Usage:
    buckets: list[Bucket]
    expiry: str | None       # raw "31-Dec"
    cycle_end: date | None   # D15
```

Fixtures in `tests/fixtures/`:

| File | Source |
| --- | --- |
| `usage_real.json` | Masked `--dump` of the real account (1.3) |
| `login_rejected.json` | Masked `--dump` output of the first real run, which had wrong credentials (1.3) |

Edge cases (null bucket, MB, unknown unit, limit 0, no `expiry_date`) are built in the tests
by copying `usage_real.json` and changing one field, so there are no hand-made fixtures to drift.

## Open questions

- ~~Where is night data?~~ Settled by D16: no night bucket. Consequence: roadmap 3.4 (night
  alert) never sends with this mapping; decide in Phase 3 whether to drop it or track Free data.
- ~~Real bad-login response?~~ Settled: HTTP 401, empty body (D7).
- **MB divisor (1024 vs 1000):** only matters if an MB bucket ever appears; revisit then.
- **Does the gateway return the 500 envelope on `UsageSummary` too?** Assumed yes (same retry);
  harmless if not.
