# Phase 2: Notify — Plan

Branch: `phase-2-notify`. See `requirements.md` for scope and decisions, `validation.md`
for the merge checklist. Each group ends with something that runs or a passing test, and with
its own commit (D1). Tests are written first in every group (D1). The order is summary first,
then Telegram (D2).

## 1. Summary text and dry run (roadmap 2.2, part a)

1.1 Write tests first in `tests/test_messages.py`:
    - `emoji`: 0 and 49 → 🟢, 50 → 🟡, 75 → 🟠, 90 and 99 → 🔴, 100 → ⛔;
    - `pct`: rounds down (`29.75` → 29), caps at 100 (used > limit), absorbs float noise
      (`66.9999999` → 67) (D11);
    - `gb_left`: 1 decimal (`6.299999…` → `6.3`), `0.04` → `<0.1`, `0` → `0.0`;
    - `gb_limit`: `40.0` → `40`, `1.7` → `1.7`, `2.5` → `2.5`;
    - `days`: 25 → `25 days`, 1 → `1 day`, 0 → `today`, past → `today`;
    - `bucket_line`: the format from message-formats.md, including a used-up bucket;
    - `summary` on `usage_real.json` with today 2026-12-06 → exactly the example in
      `requirements.md`;
    - `summary` respects `order`: a key left out of `order` is not shown; order follows `order`;
    - cycle end unknown → `Cycle end date not reported`, no forecast line;
    - no buckets → `No data buckets reported by MySLT.`
1.2 Implement `slt_alert/messages.py` (D3, D4, D11).
1.3 Write tests first in `tests/test_main.py` (SLT calls monkeypatched to return
    `usage_real.json`, `now` fixed to 2026-12-06 07:05 SLST, a temp `config.yaml`):
    - `--now --dry-run` with only the four SLT vars → exit 0, stdout is exactly the summary;
    - `--now --dry-run` with a reordered/shortened `buckets` list in config → output follows it;
    - missing config file → exit 1, `Config error: …`;
    - `SltError` from login → exit 1, `Read failed: …` on stderr, no secrets in output (D9);
    - `--dump --now` → argparse error, exit 2 (D8);
    - plain run and `--dry-run` alone → `Config OK` (D8); Phase 0/1 tests stay green.
1.4 In `main.py`: `load_config()` (D5); add `--now`, `--dry-run`; `main(argv, env_path,
    environ, config_path, now)` (D12); local today from `timezone`; fetch → `slt.parse` →
    `messages.summary(usage, today, config["buckets"])` → print when dry-running.
1.5 `pytest` green. Run `python -m slt_alert.main --now --dry-run` on the real account and look
    at the output together.
1.6 Add the `messages.py` row to `specs/architecture.md` (layout and modules table).
1.7 Commit: "Add summary message and --now --dry-run (Phase 2.2a)".

## 2. Telegram sender (roadmap 2.1)

2.1 Write tests first in `tests/test_telegram.py`, with a `FakeSession` like
    `tests/test_slt.py`'s and a recording no-op `sleep`:
    - success: posts to `https://api.telegram.org/bot<token>/sendMessage`, JSON
      `{"chat_id": …, "text": …}`, no `parse_mode`, 20 s timeout; returns without error;
    - HTTP 502 twice then success → 3 calls, sleeps `[2, 4]`;
    - `requests.Timeout` and `requests.ConnectionError` are retried (D6);
    - 3 failures in a row → `TelegramError` after exactly 3 calls;
    - HTTP 401 / 400 / 429 → `TelegramError` after **1** call, containing Telegram's
      `description` (e.g. `Unauthorized`, `Bad Request: chat not found`);
    - HTTP 200 with `ok: false` or a non-JSON body → `TelegramError`, 1 call;
    - the token appears in no `TelegramError` message, including one built from a
      `ConnectionError` whose text contains the full URL; `__cause__` is `None` (D7).
2.2 Implement `TelegramError` and `send()` in `slt_alert/telegram.py` (D6, D7).
2.3 Write `README.md`: title, one-line description, **Telegram setup** section (D10).
2.4 `pytest` green. User creates the bot following the README and fills `TELEGRAM_BOT_TOKEN`
    and `TELEGRAM_CHAT_ID` in `.env` (anytime before group 3's manual run).
2.5 Commit: "Add Telegram sender and setup steps (Phase 2.1)".

## 3. Send with `--now` (roadmap 2.2, part b)

3.1 Write tests first in `tests/test_main.py` (SLT and `telegram.send` monkeypatched):
    - `--now` with all six vars → `telegram.send` called once with the token, chat id and the
      exact summary text; stdout `Summary sent.`; exit 0;
    - `--now` with a Telegram var missing → exit 1 naming it; `--now --dry-run` does not need it;
    - `TelegramError` → exit 1, message on stderr, token nowhere in stdout/stderr (D9);
    - `--now --dry-run` never calls `telegram.send`.
3.2 Wire `--now` in `main.py`: after building the summary, `telegram.send(requests.Session(), …)`.
3.3 `pytest` green.
3.4 **Manual, with the user:**
    1. `python -m slt_alert.main --now`: the summary arrives in Telegram and looks right (D13).
    2. `TELEGRAM_BOT_TOKEN=123:wrong python -m slt_alert.main --now; echo $?` → exit 1,
       `Telegram send failed: HTTP 401 …`, and `123:wrong` appears nowhere in the output.
3.5 Commit: "Send the summary with --now (Phase 2.2b)".

## 4. Wrap up

4.1 Run every check in `validation.md`.
4.2 Tick 2.1 and 2.2 in `specs/roadmap.md`.
4.3 Record any decision changed during the work in `requirements.md`.
4.4 Commit on `phase-2-notify`; ready for merge into `main`.
