# Phase 1: Read SLT data — Validation

The branch `phase-1-read-slt-data` can merge into `main` only when every box below is ticked.

## 1. Tests pass

- [x] `pytest` is green and includes:
      - login (plan 1.1): success request shape, gateway-envelope retry with sleeps `[2, 4]`,
        5xx/timeout/connection retry, `SltUnavailable` after 3 tries, 4xx and missing token →
        `SltError` after 1 call, no secrets in messages;
      - usage (plan 2.1): request shape, retry, `isSuccess` false/missing, non-JSON body;
      - dump (plan 3.1): `mask()` cases; `--dump` with only SLT vars, missing SLT var, rejected
        login, no secrets in output; Phase 0 env tests unchanged and green;
      - parse (plan 4.2): real-fixture numbers, units, skipped buckets, main from `Standard`
        and no night bucket per D16, cycle end incl. Dec→Jan rollover;
      - fixture guard (plan 4.1).
- [x] Tests make no network calls: `pytest` passes with networking off
      (e.g. `unshare -rn .venv/bin/pytest`), or by inspection, every test uses `FakeSession` or a monkeypatch.
- [x] Each roadmap item is its own commit: `git log --oneline main..` shows the 1.1, 1.2,
      1.3 and 1.4 commits.

## 2. Manual run checks

- [x] Real dump works with only the SLT vars set:
      ```
      $ python -m slt_alert.main --dump; echo $?
      {
        "isSuccess": true,
        ...
      }
      0
      ```
- [x] `tests/fixtures/usage_real.json` parses to exactly the limit/used values and cycle end
      date the MySLT app showed at dump time (asserted in `tests/test_parse.py`, with the date
      in a comment).
- [x] A real rejected login exits 1, prints `Dump failed: Login rejected (HTTP 401)` on
      stderr, and its masked response is saved as `tests/fixtures/login_rejected.json`
      (captured from the first run, which had wrong credentials; D11). D7 matches it.
- [x] Main/night decision D16 is written in `requirements.md`, based on the real dump, and
      `architecture.md`'s main and night rows agree with it.
- [x] With Telegram vars missing, `python -m slt_alert.main` (no flag) still exits 1 naming them.

## 3. No secrets tracked

- [x] `tests/test_fixtures.py` passes (no `94…`/`0…` numbers, emails or `eyJ…` tokens in
      `tests/fixtures/`, and none of the local `.env` SLT values).
- [ ] The account holder has read `usage_real.json` and `login_rejected.json` and confirms
      nothing personal is left.
- [x] `git log -p main..` contains no real credentials, tokens or subscriber id. (The MySLT
      login email equals the git author email, so it appears only in commit headers, as on `main`.)
- [x] `git status` with a real `.env` present does not show `.env`.

## 4. Housekeeping

- [x] Layout matches `specs/architecture.md`: all MySLT code in `slt_alert/slt.py`, wiring in
      `slt_alert/main.py`, no new runtime or dev dependencies in `requirements*.txt`.
- [x] Roadmap items 1.1, 1.2, 1.3, 1.4 ticked in `specs/roadmap.md`.
- [x] Any decision changed during the work is recorded in `requirements.md` (at least D16;
      D7 if the captured rejection differed).
