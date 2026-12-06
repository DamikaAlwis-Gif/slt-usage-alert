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
│   ├── rules.py              # pure functions: state + buckets + now → (messages, new state)
│   ├── messages.py           # pure text building for every message format
│   ├── telegram.py           # sendMessage
│   ├── state.py              # load/save state.json
│   └── main.py               # wiring, CLI flags, health handling
├── tests/                    # pytest, no network; fixtures = sample API responses
├── config.yaml
├── requirements.txt
└── .github/workflows/check.yml
```

## Modules and boundaries

| Module | Responsibility | Depends on | Pure? |
| --- | --- | --- | --- |
| `slt.py` | HTTP to MySLT; retry gateway 500 (3 tries, 2 s/4 s backoff); turn the response into `Bucket`s | `requests` | Parse: yes. Fetch: no |
| `rules.py` | All decisions: thresholds, summary, night, reset, forecast, first-run baseline | nothing | **Yes**: all behaviour is unit-tested here |
| `messages.py` | Turn buckets, dates and state into message text (`message-formats.md`); no decisions | nothing | **Yes** |
| `telegram.py` | Send one text message; raise if not `ok` | `requests` | No |
| `state.py` | Read/write `state.json`; missing file → empty state | stdlib | No |
| `main.py` | Load config/env → fetch → rules → send → save; flags `--now`, `--dry-run`, `--dump` | all | No |

Rule: **only `rules.py` decides anything.** `messages.py` only says what a message reads; the other modules move data in and out.

## Data model

```python
Bucket(key, label, limit_gb, used_gb)    # remaining_gb, pct_used are derived
```

| Key | Label | Source in `UsageSummary.dataBundle` |
| --- | --- | --- |
| `main` | Main | `my_package_info.usageDetails[]` line named `Standard` (the anytime allowance), else `my_package_summary` |
| `night` | Night | **Not produced in v1.** The real account has no night line; its 60 GB "Free" part is only visible as Total − Standard, and the user chose not to track it (Phase 1, D16). |
| `extra_gb` | Extra GB | `extra_gb_data_summary` |
| `addons` | Add-ons | `vas_data_summary` |
| `bonus` | Bonus | `bonus_data_summary` |

Null buckets and buckets with limit 0 (e.g. `free_data_summary`) are skipped. `MB` values are converted to GB. `expiry_date` gives the cycle end
date (year inferred).

## State (`state.json`)

```json
{
  "cycle": "31-Dec",
  "fired": { "main": [50, 75], "addons": [100] },
  "last_summary": "2026-12-05",
  "last_night": "2026-12-05",
  "last_ok": "2026-12-05T07:02:11+05:30",
  "last_health": null,
  "main_used": 62.4
}
```

## Rules (in run order)

1. **Baseline:** no state → mark every crossed threshold as fired, send one "set up" summary.
2. **Reset:** `cycle` changed, or `main_used` dropped → clear `fired`, send "new cycle".
3. **Thresholds:** for each bucket, new crossed thresholds → mark all fired, send one alert for the highest.
4. **Night:** local time in 00:00–07:00, `last_night` ≠ today, night remaining > 0 → send.
5. **Summary:** local time ≥ 07:00, `last_summary` ≠ today (or `--now`) → send, including a forecast line.
6. **Health** (in `main.py`, on fetch failure): `last_ok` older than 24 h and no health alert in 24 h → send.

Forecast: `rate = main.used / days_elapsed_in_cycle`; `days_left = main.remaining / rate`;
warn if it runs out before the reset date.

## Failure handling

| Failure | Behaviour |
| --- | --- |
| Gateway 500 / timeout | Retry 3×, then exit 0 (skipped run); health rule may alert |
| Login rejected | Exit 0 and log the error; the health rule alerts after 24 h |
| Telegram send fails | Do not save state; next run retries (a duplicate is possible) |
| Cache lost | Treated as a first run, so there is no alert burst |

## Scheduling

Cron `35 * * * *` (UTC) = :05 past each hour in Sri Lanka. Times are checked in code against
`Asia/Colombo`, so late runs still behave correctly. `concurrency: slt-check` prevents overlapping runs.
