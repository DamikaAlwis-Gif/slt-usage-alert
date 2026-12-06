# Phase 1: Read SLT data — Plan

Branch: `phase-1-read-slt-data`. See `requirements.md` for scope and decisions, `validation.md`
for the merge checklist. Each group ends with something that runs or a passing test, and with
its own commit (D1). Tests are written first in every group (D2).

## 1. Login (roadmap 1.1)

1.1 Write tests first in `tests/test_slt.py`, using a hand-written `FakeSession` (queued
    responses, records each call) and a recording no-op `sleep` (D3):
    - success: posts to `…/Account/Login` with form `username`, `password`, `channelID=WEB`,
      header `X-IBM-Client-Id`, a 20 s timeout (D4), and returns `accessToken`;
    - gateway envelope `{"httpCode":"500","httpMessage":"URL Open error"}` twice, then success:
      returns the token after 3 calls and sleeps `[2, 4]`;
    - HTTP 503, `requests.Timeout` and `requests.ConnectionError` are each retried (D5);
    - 3 gateway failures in a row → `SltUnavailable`, exactly 3 calls, sleeps `[2, 4]`;
    - HTTP 401/400 → `SltError` (not `SltUnavailable`) after **1** call (D7);
    - 200 with `accessToken` missing, `null` or `""` → `SltError` after 1 call;
    - SLT's reason (`errorMessege` / `errorMessage` / `message`) appears in the error text;
    - no exception message contains the password or username.
1.2 Implement in `slt.py`: `BASE_URL`, `SltError`, `SltUnavailable` (D6), a private
    `_request(session, method, path, *, sleep, **kwargs)` with the retry rule (D5), and
    `login()` (D7).
1.3 `pytest` green. Commit: "Add MySLT login with gateway retry (Phase 1.1)".

## 2. Usage fetch (roadmap 1.2)

2.1 Write tests first in `tests/test_slt.py`:
    - success: `GET …/BBVAS/UsageSummary` with `params={"subscriberID": …}`,
      `Authorization: Bearer <token>`, `X-IBM-Client-Id`, 20 s timeout; returns the dict;
    - gateway envelope then success → retried like login (shared helper);
    - `isSuccess: false, errorMessege: "Invalid subscriber"` → `SltError` containing the reason, 1 call;
    - `isSuccess` missing or not exactly `true` → `SltError`;
    - non-JSON body → `SltError`.
2.2 Implement `get_usage()` (D8).
2.3 `pytest` green. Commit: "Add MySLT usage fetch (Phase 1.2)".

## 3. Raw dump (roadmap 1.3)

3.1 Write tests first:
    - `tests/test_slt.py`, `mask()` (D10): masks the listed keys, top-level `name`, strings
      containing the subscriber id in `94…` and `0…` form, the username, the password, and any
      `94\d{9}`; keeps `package_name`, `usageDetails[].name` and all numbers; does not modify
      its input.
    - `tests/test_main.py`, with `slt.login`/`slt.get_usage` monkeypatched:
      - `main(["--dump"])` with only the four SLT vars set → exit 0, stdout is valid JSON,
        already masked (D9);
      - `--dump` with an SLT var missing → exit 1, names only the missing SLT vars;
      - no flag with Telegram vars missing → exit 1 as before (Phase 0 tests still pass);
      - `SltError` from login → exit 1, `Dump failed: …` on stderr; rejected-login body
        printed masked to stdout (D11, D18);
      - no secret value appears in stdout or stderr.
3.2 Implement `mask()` in `slt.py`. In `main.py`, add `argparse` with `--dump`, change
    `main(env_path, environ)` to `main(argv=None, env_path=…, environ=None)`, add the
    `SLT_REQUIRED_VARS` check for `--dump`, and wire `requests.Session()` → `login` → `get_usage`
    → `mask` → `json.dumps(indent=2, ensure_ascii=False)`. Keep `load_env`/`require` unchanged.
    Make `SltError` carry the raw response so the dump can print it (D11).
3.3 `pytest` green.
3.4 **Manual, with the user. This is where the night decision is made.**
    1. Open the MySLT app and note each bucket's limit/used and the cycle end date.
    2. `python -m slt_alert.main --dump > tests/fixtures/usage_real.json`
    3. User reads the file and confirms nothing personal is left.
    4. `SLT_PASSWORD=wrong-on-purpose python -m slt_alert.main --dump > tests/fixtures/login_rejected.json`
       (one attempt only). If the response shape differs from D7, adjust D7 and the 1.1 tests.
       *Done differently: the first real run had wrong credentials and gave this capture (D11).*
    5. Look at the dump together: is there a `usageDetails` line with "night" in its name, a
       populated `free_data_summary`, or neither? Record the mapping as **D16** in
       `requirements.md` (and update the night row in `architecture.md` if it changes).
       Record the app numbers from step 1 for the 4.x test.
3.5 Commit: "Add --dump with masking and real usage fixtures (Phase 1.3)".

## 4. Parse buckets (roadmap 1.4)

Starts only once D16 is recorded.

4.1 Write `tests/test_fixtures.py` first (D17): every file in `tests/fixtures/` is free of
    `94\d{9}`, `0\d{9}`, emails and `eyJ…` tokens, and (if `.env` exists locally) of its
    `SLT_USERNAME`, `SLT_PASSWORD` and `SLT_SUBSCRIBER_ID` values.
4.2 Write tests first in `tests/test_parse.py`:
    - `Bucket`: `remaining_gb` clamps at 0 when used > limit; `pct_used` unrounded (D12);
    - `usage_real.json` → exactly the buckets, limits and used values the MySLT app showed
      (comment with the date), in key order, with `expiry` and `cycle_end` (D17);
    - strings `"100.0"` → floats; `MB` ÷ 1024; unknown unit → `SltError` naming the unit and
      bucket; `"abc"` limit → `SltError` (D13);
    - a bucket set to `null`, and one with limit `"0.0"` → skipped (D14);
    - main from the `Standard` line, falling back to `my_package_summary` when it is absent;
      no `night` bucket is ever produced (D16);
    - `expiry_date` missing → `expiry` and `cycle_end` are `None`; `"05-Jan"` with today
      2026-12-20 → 2027-01-05; `"31-Dec"` with today 2027-01-01 → 2026-12-31; `"31-Dec"`
      with today 2026-12-06 → 2026-12-31 (D15).
    Variants are built by `copy.deepcopy` of the real fixture and changing one field.
4.3 Implement `Bucket`, `Usage`, the `SOURCES` table (key, label, `dataBundle` field) and
    `parse(data, today)` in `slt.py` (D12–D16).
4.4 `pytest` green. Commit: "Parse MySLT usage into buckets (Phase 1.4)".

## 5. Wrap up

5.1 Run every check in `validation.md`.
5.2 Tick 1.1, 1.2, 1.3, 1.4 in `specs/roadmap.md`.
5.3 Record any decision changed during the work in `requirements.md` (D7 after the capture,
    D16 after the dump), and update `architecture.md` if the night source changed.
5.4 Commit on `phase-1-read-slt-data`; ready for merge into `main`.
