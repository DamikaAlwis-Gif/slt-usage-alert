# Phase 2: Notify — Validation

The branch `phase-2-notify` can merge into `main` only when every box below is ticked.

## 1. Tests pass

- [ ] `pytest` is green and includes:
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
- [ ] Tests make no network calls: `unshare -rn .venv/bin/pytest` is green (or, by inspection,
      every test uses a fake session or a monkeypatch).
- [ ] Each task group is its own commit: `git log --oneline main..` shows the 2.2a, 2.1 and
      2.2b commits.

## 2. Manual run checks

- [ ] Dry run on the real account prints the summary and sends nothing:
      ```
      $ python -m slt_alert.main --now --dry-run; echo $?
      📊 SLT data · <Day D Mon>
      Cycle ends 31 Dec (<N> days)

      🟢 Main: … of 40 GB left (…% used)
      …
      0
      ```
- [ ] Real send: `python -m slt_alert.main --now` prints `Summary sent.`, exits 0, and the
      summary arrives in the Telegram chat and looks right (D13).
- [ ] Real wrong token: `TELEGRAM_BOT_TOKEN=123:wrong python -m slt_alert.main --now; echo $?`
      exits 1 with `Telegram send failed: HTTP 401 …` on stderr, and `123:wrong` appears nowhere
      in stdout or stderr.
- [ ] Following only `README.md`'s Telegram setup section was enough to create the bot and find
      the chat id.

## 3. No secrets tracked

- [ ] `git log -p main..` contains no bot token, chat id, SLT credentials or subscriber id.
- [ ] `git status` with the filled-in `.env` present does not show `.env`.
- [ ] `tests/test_fixtures.py` still passes (no new fixture leaks).

## 4. Housekeeping

- [ ] Layout matches `specs/architecture.md`, which now lists `slt_alert/messages.py`; message
      text only in `messages.py`, HTTP to Telegram only in `telegram.py`, wiring in `main.py`.
- [ ] No new runtime or dev dependencies in `requirements*.txt`.
- [ ] Roadmap items 2.1 and 2.2 ticked in `specs/roadmap.md`.
- [ ] Any decision changed during the work is recorded in `requirements.md`.
