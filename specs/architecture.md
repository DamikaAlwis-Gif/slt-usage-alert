# Architecture

One stateless Python job, started every hour by GitHub Actions. Each run: load state → read
MySLT → normalise buckets → apply rules → send Telegram messages → save state.

```
 GitHub Actions cron ──trigger──▶ main.py ◀──HTTPS──▶ MySLT API
   (hourly, UTC)                    │                  (login, UsageSummary)
                                    │ buckets
                                    ▼
 Actions cache  ◀──read/write──▶ rules.py ──messages──▶ Telegram Bot API ──▶ my phone
 (state.json)
```

## Layout

```
slt-usage-alert/
├── specs/                    # this constitution + feature specs
├── slt_alert/
│   ├── slt.py                # MySLT client: login, usage, retries; parse → buckets
│   ├── rules.py              # pure functions: state + usage + now → messages, each with its state
│   ├── messages.py           # pure text building for every message format
│   ├── telegram.py           # sendMessage
│   ├── state.py              # load/save state.json
│   └── main.py               # wiring, CLI flags, health handling
├── tests/                    # pytest, no network; fixtures = sample API responses
├── config.yaml
├── requirements.txt
└── .github/workflows/        # tests.yml (CI); check.yml (hourly run + state cache)
```

## Modules and boundaries

| Module | Responsibility | Depends on | Pure? |
| --- | --- | --- | --- |
| `slt.py` | HTTP to MySLT; retry gateway 500 (3 tries, 2 s/4 s backoff); turn the response into `Bucket`s | `requests` | Parse: yes. Fetch: no |
| `rules.py` | All decisions: warnings, summary, new month, forecast, first-run baseline, health alert | nothing | **Yes**: all behaviour is unit-tested here |
| `messages.py` | Turn buckets, dates and state into message text (`message-formats.md`); no decisions | nothing | **Yes** |
| `telegram.py` | Send one text message; raise if not `ok` | `requests` | No |
| `state.py` | Read/write `state.json`; missing file → empty state | stdlib | No |
| `main.py` | Load config/env/state → fetch → rules → send each message → save after each; ping healthchecks.io; run report line; flags `--now`, `--dry-run`, `--dump` | all | No |

Rule: **only `rules.py` decides anything.** `messages.py` only says what a message reads; the other modules move data in and out.

## Data model, state and rules

```python
Bucket(key, label, limit_gb, used_gb, renews=None)   # remaining_gb, pct_used are derived
Usage(buckets, expiry, cycle_end, reported_at, addons_failed=False)
```

Buckets: `main` (only the `Standard` line), `extra_gb`, one `addon:<name>` per add-on (from the
add-ons list; the `addons` total from the usage reply only when that list can't be read), `bonus`;
null or zero-limit buckets are skipped, MB is converted to GB. The source of each bucket, the
`state.json` shape, the warning levels and the run order of the rules are decided in
[`2026-12-12-phase-3a-rules/requirements.md`](2026-12-12-phase-3a-rules/requirements.md), and for
add-ons in
[`2026-12-12-phase-3b-add-ons-by-name/requirements.md`](2026-12-12-phase-3b-add-ons-by-name/requirements.md); the health
state (`last_ok`, `read_failure`), exit codes, ping and cache in
[`2026-12-12-phase-4-automate/requirements.md`](2026-12-12-phase-4-automate/requirements.md); message
text is in [`message-formats.md`](message-formats.md).

## Failure handling

| Failure | Behaviour |
| --- | --- |
| Gateway 500 / timeout | Retry 3×, then `Read failed: …`, exit 0 (green); no healthchecks.io ping, the error goes to its `/log`; the health rule alerts after 24 h |
| Login rejected | Same: `Read failed: Login rejected (HTTP 401)`, exit 0, `/log`, health alert after 24 h |
| Job stops running or keeps failing to read | No ping for ~2 h → healthchecks.io alerts (Phase 4 D1) |
| Missing env, config error, crash | Exit 1 (red); GitHub's "failed workflows" email |
| Add-ons list fails alone | Run continues with the add-ons total; no add-on alerts; one warning per 24 h of failures |
| Telegram send fails | State is saved after each delivered message (and the cache saves it); the run stops with exit 1 and the rest are rebuilt next run (a rare duplicate is possible) |
| Cache lost | Treated as a first run, so there is no alert burst |

## Scheduling

Main timer: [cron-job.org](https://cron-job.org) calls the `workflow_dispatch` API
(`POST …/actions/workflows/check.yml/dispatches`, body `{"ref":"main"}`) at `17 * * * *`
Asia/Colombo. It uses a fine-grained token limited to this repository with **Actions: Read and
write**, stored only in cron-job.org. The workflow has no `schedule` of its own: GitHub's cron
never fired in ~19 slots from 12 Dec 2026, and in a public repo GitHub switches a scheduled
workflow off after 60 days without a commit, after which it refuses the API calls too. Times are
checked in code against `Asia/Colombo`, so late runs still behave correctly. `concurrency: slt-check` prevents overlapping runs.
`state.json` lives in the Actions cache: each run restores the newest `slt-state-*` entry and
saves a new one only when the file changed (a cache key can't be overwritten).
