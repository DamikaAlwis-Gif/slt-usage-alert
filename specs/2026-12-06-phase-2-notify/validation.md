# Phase 2: Notify — Validation

The branch `phase-2-notify` can merge into `main` only when every box below is ticked.

## 1. Tests pass

- [x] `pytest` is green and includes:
      - messages (plan 1.1): emoji bands, `pct` floor/cap/float noise, `gb_left` incl. `<0.1`
        and `0.0`, `gb_limit`, `days`, `bucket_line`, real-fixture summary equal to the
        `requirements.md` example, `order` filtering, unknown cycle end, no buckets;
      - main dry run (plan 1.3): `--now --dry-run` with SLT vars only, config order, missing
        config, `Read failed`, `--dump --now` rejected, plain run still `Config OK`;
      - telegram (plan 2.1): request shape, retry on 5xx/timeout/connection with sleeps `[2, 4]`,
        no retry on 4xx/429/`ok: false`, `TelegramError` text, token never in messages;
      - main send (plan 3.1): `--now` sends the exact summary, missing Telegram var, `TelegramError`
        → exit 1 without the token, dry run never sends;
      - all Phase 0 and Phase 1 tests unchanged and green.
- [x] Tests make no network calls: `unshare -rn .venv/bin/pytest` is green (or, by inspection,
      every test uses a fake session or a monkeypatch).
- [x] Each task group is its own commit: `git log --oneline main..` shows the 2.2a, 2.1 and
      2.2b commits.

## 2. Manual run checks

- [x] Dry run on the real account prints the summary and sends nothing:
      ```
      $ python -m slt_alert.main --now --dry-run; echo $?
      📊 SLT data · Sun 6 Dec
      Cycle ends 31 Dec (25 days)

      🟢 Main: 28.0 of 40 GB left (30% used)
      🔴 Extra GB: 6.3 of 80 GB left (92% used)
      🟡 Add-ons: 5.4 of 20 GB left (73% used)
      ⛔ Bonus: 0.0 of 1.7 GB left (100% used)
      0
      ```
      (Real run, 2026-12-06.)
- [x] Real send: `python -m slt_alert.main --now` prints `Summary sent.`, exits 0, and the
      summary arrives in the Telegram chat and looks right (D13). Confirmed by the account holder, 2026-12-06.
- [x] Real wrong token: `TELEGRAM_BOT_TOKEN=123:wrong python -m slt_alert.main --now; echo $?`
      exits 1 with `Telegram send failed: HTTP 401 …` on stderr, and `123:wrong` appears nowhere
      in stdout or stderr.
- [x] Following only `README.md`'s Telegram setup section was enough to create the bot and find
      the chat id.

## 3. No secrets tracked

- [x] `git log -p main..` contains no bot token, chat id, SLT credentials or subscriber id. (The MySLT
      login email equals the git author email, so it appears only in commit headers, as on `main`.)
- [x] `git status` with the filled-in `.env` present does not show `.env`.
- [x] `tests/test_fixtures.py` still passes (no new fixture leaks).

## 4. Housekeeping

- [x] Layout matches `specs/architecture.md`, which now lists `slt_alert/messages.py`; message
      text only in `messages.py`, HTTP to Telegram only in `telegram.py`, wiring in `main.py`.
- [x] No new runtime or dev dependencies in `requirements*.txt`.
- [x] Roadmap items 2.1 and 2.2 ticked in `specs/roadmap.md`.
- [x] Any decision changed during the work is recorded in `requirements.md`.
