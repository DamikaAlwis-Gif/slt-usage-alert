# Phase 2: Notify — Requirements

Branch: `phase-2-notify` · Roadmap items: 2.1, 2.2

## Context

Phase 1 left `slt.py` able to log in, fetch the usage summary and parse it into `Bucket`s plus
a cycle end date (`Usage`). Nothing is sent anywhere yet: `telegram.py` is an empty stub and a
plain run only prints `Config OK`. Phase 2 adds the morning-summary text, a Telegram sender and
the `--now` / `--dry-run` flags, ending in the first end-to-end run: real MySLT data arriving
as a Telegram message on the phone. There are no rules or state yet (Phase 3), so nothing is
sent automatically.

Guidance: `specs/mission.md` (simple over clever, fail loud not noisy), `specs/tech-stack.md`
(Telegram `sendMessage`; `requests` and `PyYAML` only; `zoneinfo` with `Asia/Colombo`),
`specs/architecture.md` (`telegram.py` and `main.py` boundaries, flags `--now`/`--dry-run`),
`specs/message-formats.md` (general rules, bucket line, §1 Morning summary).

The Telegram bot does not exist yet (`.env` still holds the placeholder values), so the work is
ordered so the summary can be checked in the terminal before the bot is created (D2).

## Scope

### In

1. **2.2a Summary text and dry run**
   - New `slt_alert/messages.py`: pure text building, no I/O (D3).
     `messages.summary(usage, today, order) -> str` plus the shared helpers Phase 3 will reuse
     (bucket line, status emoji, GB and % formatting, cycle line).
   - The summary exactly as `message-formats.md` §1 shows it, **without the forecast line** (D4).
   - `load_config(path)` in `main.py` reads `config.yaml`; `timezone` and `buckets` are used (D5).
   - `python -m slt_alert.main --now --dry-run` fetches real data and prints the summary;
     needs only the four SLT variables (D8).
2. **2.1 Telegram sender**
   - `telegram.send(session, token, chat_id, text, sleep=time.sleep)` with retry (D6) and
     `TelegramError` (D7).
   - New `README.md` with a "Telegram setup" section: BotFather, finding the chat id, filling
     `.env`, test command (D10).
3. **2.2b Send with `--now`**
   - `python -m slt_alert.main --now` fetches, builds the summary and sends it (D8, D9).

### Out

- Forecast line: roadmap 3.6 (D4).
- Every other message format (threshold, night, reset, health, set-up): Phase 3 and 4.3.
- State, rules, "once a day after 07:00": Phase 3. A plain run (no flags) still prints `Config OK`.
- Exit 0 on a skipped hourly run, health alert: Phase 4 (4.3).
- Checking `config.yaml` values beyond what this phase reads (`thresholds`, `summary`, `night`,
  `health` are loaded but unused): Phase 3.
- The rest of the README (setup, config reference, client-id rotation): roadmap 5.1.

## Decisions

| # | Decision | Why |
| --- | --- | --- |
| D1 | One branch and spec folder; **tests first** in every group; **one commit per task group** (three groups, plan 1–3). | User's choice; same as Phase 1. |
| D2 | Build order: summary text + `--now --dry-run` first, then the Telegram sender + README, then `--now` sending. | User's choice: the bot does not exist yet; the real summary can be checked in the terminal first. |
| D3 | Message text lives in a new **`slt_alert/messages.py`**: pure functions, no I/O, no decisions. `rules.py` decides *whether* to send; `messages.py` says *what* it says. `architecture.md` gets a row for it. | User's choice: Phase 3 adds five more formats sharing the same pieces; keeps `rules.py` focused and easy to test. |
| D4 | The Phase 2 summary has **no forecast line**; it ends after the bucket block. With the cycle end unknown, only the line `Cycle end date not reported` is shown (the "No forecast" line arrives with 3.6). | User's choice: keeps the phase small; 3.6 also settles how the cycle start is worked out. |
| D5 | `load_config(path=Path("config.yaml"))` in `main.py` returns the `yaml.safe_load` dict. A missing or unreadable file → exit 1 with `Config error: …`. Used now: `timezone` (today's local date, for `parse` and the header) and `buckets` (which buckets appear, and their order). Buckets not listed are left out; listed keys with no `Bucket` (e.g. `night`, per Phase 1 D16) are simply absent. | message-formats.md: bucket order comes from `config.yaml`. Configuration over code. |
| D6 | `telegram.send`: `POST https://api.telegram.org/bot<token>/sendMessage`, JSON `{"chat_id", "text"}`, no `parse_mode`, 20 s timeout. Success = HTTP 200 and `ok: true`. **Retry: at most 3 attempts, waiting 2 s then 4 s, on HTTP 5xx, `requests.Timeout` or `requests.ConnectionError`.** No retry on 4xx (including 429) or `ok: false`. | User's choice: rides out short blips. Accepted cost: if a reply is lost after Telegram delivered the message, a retry sends a duplicate. Same numbers as MySLT (Phase 1 D5). |
| D7 | Failures raise `TelegramError("Telegram send failed: HTTP 401 Unauthorized")`, using Telegram's `description` when present. **The bot token never appears** in any exception message or output: it is scrubbed from text taken from `requests` exceptions (which include the URL), and exceptions are re-raised `from None`. | The token is in the URL; Actions logs are visible. Fail loud, not leaky. |
| D8 | Flags. `--now`: build and send the summary. `--dry-run`: print instead of send; with `--now` it prints the exact summary text. `--dry-run` needs only the four SLT variables (like `--dump`); `--now` without `--dry-run` needs all six. `--dump` cannot be combined with `--now`/`--dry-run` (argparse error, exit 2). A plain run (no flags), and `--dry-run` alone, still print `Config OK` until Phase 3. | User's choice: `--dry-run` keeps one meaning in Phase 3, "print whatever this run would send". Works before the bot exists. |
| D9 | `--now` is a manual command, so it fails loud: `SltError` → exit 1, `Read failed: <reason>` on stderr; `TelegramError` → exit 1, `<message>` on stderr; config error → exit 1. Success prints `Summary sent.` and exits 0. | mission.md: fail loud. Exit-0-on-skip for hourly runs is Phase 4. |
| D10 | `README.md` is created now with only a title, one-line description and a **Telegram setup** section: create the bot with @BotFather (`/newbot` → token), send the bot any message, open `https://api.telegram.org/bot<TOKEN>/getUpdates` and read `result[].message.chat.id`, put both in `.env`, test with `--now --dry-run` then `--now`. | Roadmap 2.1. The rest of the README is roadmap 5.1. |
| D11 | Formatting rules from `message-formats.md`, plus two precision rules: % used = `floor(round(pct_used, 6))`, capped at 100, so float noise like `66.99999…` doesn't read `66%`, and at most 99 while any data is left, so `100%` really means used up; limits print with up to 2 decimals and trailing zeros dropped (`40`, `1.7`, `2.5`). Days left: `0` → `today`, `1` → `1 day`, else `N days`; a cycle end already in the past also shows `today`. | The real fixture produces float noise (`6.299999…` remaining). Past cycle ends are a cycle-reset concern (3.5). |
| D12 | `main()` takes `config_path` and `now` (an aware `datetime`, default `datetime.now(ZoneInfo(timezone))`) so tests fix the date. | Tests must not depend on the day they run. |
| D13 | Merge needs one real `--now` send that **arrives and looks right** (no line-by-line check against the app), and one real wrong-token run showing a clean error with no token in the output. | User's choice. The numbers were already checked against the app in Phase 1 (D17). |

## Summary example

From `tests/fixtures/usage_real.json`, with today = Sun 6 Dec 2026 and the default `buckets`
order (no night bucket, Phase 1 D16):

```
📊 SLT data · Sun 6 Dec
Cycle ends 31 Dec (25 days)

🟢 Main: 28.1 of 40 GB left (29% used)
🔴 Extra GB: 6.3 of 80 GB left (92% used)
🟡 Add-ons: 6.6 of 20 GB left (67% used)
⛔ Bonus: 0.0 of 1.7 GB left (100% used)
```

## `messages.py` surface

```python
def emoji(pct: int) -> str                      # 🟢 🟡 🟠 🔴 ⛔ bands
def pct(bucket) -> int                          # D11
def gb_left(bucket) -> str                      # "28.1", "<0.1", "0.0"
def gb_limit(limit_gb: float) -> str            # "40", "1.7"
def days(cycle_end: date, today: date) -> str   # "25 days", "1 day", "today"
def bucket_line(bucket) -> str                  # "🟢 Main: 28.1 of 40 GB left (29% used)"
def cycle_line(cycle_end: date | None, today: date) -> str
def summary(usage, today: date, order: list[str]) -> str
```

## Open questions

- **Telegram 429 (rate limit):** not retried (D6). With one chat and at most a few messages an
  hour it should never happen; revisit if it does.
- **Night bucket:** still never produced (Phase 1 D16); `night` stays in the default `buckets`
  list and is harmlessly absent. Phase 3 decides whether to drop it.
