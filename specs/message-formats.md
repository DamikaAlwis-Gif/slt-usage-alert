# Message formats

How every Telegram message looks and where each value comes from. Design only: tasks 2.2
(summary) and 3.x (rules) implement these. Change this file first if a format changes.

## General rules

| Topic | Rule |
| --- | --- |
| Formatting | Plain text, no `parse_mode`. Nothing to escape, nothing to break. Line breaks and emoji only. |
| Language | Short, no greeting, no sign-off. The first line says what the message is about. |
| GB values | `remaining_gb` always 1 decimal (`37.6 GB`). Limits drop a trailing `.0` (`100 GB`, `2.5 GB`). MB values have already been converted to GB by the parser (1.4). |
| Tiny remainder | `0 < remaining < 0.05` shows as `<0.1 GB`, so it never reads `0.0 GB` while data is left. |
| Exactly used up | `remaining_gb == 0` (or below 0, clamped) shows `0.0 GB` and the ⛔ marker. |
| % used | Computed by us: `used / limit × 100`, **rounded down** to a whole number, capped at 100. Rounding down means `100%` only appears when the bucket is really used up, so it matches the 100% threshold. (SLT's own `percentage` field is ignored.) |
| Dates | Local SLST. Day + short month: `31 Dec`. With weekday where it is "today": `Sat 5 Dec`. Times are 24 h `07:05`. |
| Days left | `26 days`, `1 day`, `today` (reset date is today). |
| Bucket order | Order of `buckets` in `config.yaml`: Main, Night, Extra GB, Add-ons, Bonus. |
| Bucket labels | From `Bucket.label` (architecture.md data model). |

### Status emoji (one per bucket line, by % used)

| % used | Emoji |
| --- | --- |
| 0–49 | 🟢 |
| 50–74 | 🟡 |
| 75–89 | 🟠 |
| 90–99 | 🔴 |
| 100 (used up) | ⛔ |

The bands are fixed, not tied to the configured thresholds, so a summary always reads the same.

### Bucket line (shared by summary, set-up and cycle reset)

```
🟡 Main: 37.6 of 100 GB left (62% used)
```

`{emoji} {label}: {remaining_gb} of {limit_gb} GB left ({pct_used}% used)`

| Field | Source | Notes |
| --- | --- | --- |
| emoji | `Bucket.pct_used` | Table above. |
| label | `Bucket.label` | |
| remaining_gb | `Bucket.remaining_gb` = `max(limit − used, 0)` | 1 decimal; `<0.1` rule. |
| limit_gb | `Bucket.limit_gb` | Trailing `.0` dropped. |
| pct_used | `Bucket.pct_used` | Rounded down, capped at 100. |

**Missing bucket** (null in the API, so no `Bucket`): the line is left out. A missing bucket
never prints "0 GB" — that would look like a used-up bucket.

**Bucket with `limit_gb == 0`**: treated as missing (no % can be computed). Left out.

**Bucket at 0 GB left:** `⛔ Add-ons: 0.0 of 10 GB left (100% used)`.

---

## 1. Morning summary

Sent once a day, first run at or after `summary.after` (07:00), or with `--now`.

```
📊 SLT data · Sat 19 Dec
Cycle ends 31 Dec (12 days)

🟡 Main: 37.6 of 100 GB left (62% used)
🟢 Night: 48.2 of 50 GB left (3% used)
🟢 Extra GB: 5.0 of 5 GB left (0% used)
⛔ Add-ons: 0.0 of 10 GB left (100% used)
🟢 Bonus: 10.0 of 10 GB left (0% used)

⚠️ At 3.3 GB/day, Main runs out around 30 Dec, 1 day before reset.
```

| Field | Source |
| --- | --- |
| `Sat 19 Dec` | Run time `now` in `timezone` (config). |
| `31 Dec` | Cycle end date from `expiry_date` (parser 1.4). |
| `12 days` | `cycle_end − today`. |
| bucket lines | All present `Bucket`s, bucket-line format. |
| forecast line | See below. |

**Cycle end unknown** (no `expiry_date`): the line reads `Cycle end date not reported` and the
forecast is replaced by `📈 No forecast: cycle end date not reported.`

**All buckets missing** (successful read but nothing usable): the bucket block is the single line
`No data buckets reported by MySLT.` and the forecast line is left out.

### Forecast line

Computed by rules 3.6 from the **Main** bucket only:
`rate = main.used_gb / days_elapsed`, `days_left = main.remaining_gb / rate`.
`days_elapsed` is time since the cycle started (start = cycle end minus one month; confirmed in 3.6).
Worked example (summary above): started 30 Nov, 19 days elapsed, 62.4 GB used → 3.3 GB/day;
37.6 GB left → 11.4 days → runs out 30 Dec, 1 day before the 31 Dec reset.

| Case | Condition | Text |
| --- | --- | --- |
| Lasts | runs out on/after the reset date, or `used == 0` | `📈 On track: at 1.1 GB/day, Main lasts until reset (31 Dec).` |
| Runs out early | run-out date before reset date | `⚠️ At 3.3 GB/day, Main runs out around 30 Dec, 1 day before reset.` |
| Already used up | `main.remaining_gb == 0` | `⛔ Main is used up, 3 days before reset.` |
| Too early | `days_elapsed < 1` | `📈 Too early to forecast (first day of the cycle).` |
| Main missing | no `main` bucket | `📈 No forecast: Main quota not reported.` |

`rate` is 1 decimal GB/day. "Run-out date" is `today + floor(days_left)`.
"N days before reset" = `cycle_end − run_out_date`; uses `1 day` for one.

---

## 2. Threshold alert

Sent when a bucket's % used crosses a threshold not yet fired this cycle. One message per bucket,
for the **highest** newly crossed threshold only (architecture rule 3).

```
🟠 Main passed 75% used
23.0 of 100 GB left (77% used). Cycle ends 31 Dec (26 days).
```

At 100%:

```
⛔ Add-ons used up
0.0 of 10 GB left (100% used). Cycle ends 31 Dec (26 days).
```

| Field | Source |
| --- | --- |
| emoji | Status emoji for the **threshold** value (75 → 🟠, 100 → ⛔). |
| `Main` | `Bucket.label` |
| `75%` | Highest newly crossed threshold (`thresholds.default` or `thresholds.per_bucket[key]`). |
| second line | Bucket-line values without the emoji/label; current `pct_used` may be above the threshold. |
| cycle part | As in the summary; left out if the cycle end is unknown. |

**Several buckets cross in one run:** one message each, in bucket order.
**Missing bucket:** no alert (nothing to compare). **0 GB left:** the "used up" variant.

---

## 3. Night data available

Sent once a night, first run inside `night.start`–`night.end` (00:00–07:00), only if night data remains.

```
🌙 Night data on until 07:00: 48.2 of 50 GB left.
```

| Field | Source |
| --- | --- |
| `07:00` | `night.end` (config). |
| GB values | The `night` `Bucket`. |

**Night bucket missing:** not sent. **0 GB left:** not sent (rule 3.4 requires remaining > 0).

---

## 4. Cycle reset

Sent when a new billing cycle is detected (expiry changed, or Main used dropped).

```
🔄 New billing cycle
Ends 31 Jan (31 days). Threshold alerts start again.

🟢 Main: 99.2 of 100 GB left (0% used)
🟢 Night: 50.0 of 50 GB left (0% used)
🟢 Extra GB: 5.0 of 5 GB left (0% used)
```

| Field | Source |
| --- | --- |
| `31 Jan`, `31 days` | New cycle end date. If unknown: `Ends: not reported. Threshold alerts start again.` |
| bucket lines | Present `Bucket`s, bucket-line format; missing buckets left out. |

No forecast line (too early in the cycle). If thresholds are already crossed in the new cycle
(unlikely), the normal threshold alerts follow in the same run.

---

## 5. Health alert

Sent by `main.py` when a read fails and the last successful read is more than
`health.alert_after_hours` (24 h) ago, at most once per 24 h.

```
⚠️ Can't read SLT usage
No successful read for 26 h (last: Thu 3 Dec, 05:05).
Last error: login rejected.
Checks continue every hour.
```

| Field | Source |
| --- | --- |
| `26 h` | `now − state.last_ok`, whole hours, rounded down. |
| `Thu 3 Dec, 05:05` | `state.last_ok` in local time. |
| `login rejected` | Category of the current run's failure, from `main.py`: `login rejected`, `MySLT gateway error`, `timeout`, `unexpected response`. Never the raw response body or any secret. |

**Never read successfully** (`last_ok` is null): second line becomes `No successful read since setup.`
How this case is triggered is decided in 4.3.

There is no "recovered" message in v1: the next morning summary shows that reads work again.

---

## 6. First-run "set up"

Sent on a run with no state (first run, or the Actions cache was lost). Replaces the morning
summary for that run; thresholds already crossed are recorded as fired without separate alerts.

```
✅ SLT usage alerts running
Tracking started (first run, or saved state was lost).
Summary every morning after 07:00. Alerts at 50, 75, 90, 100% used.
Add-ons alerts at 90, 100% used.

Cycle ends 31 Dec (26 days)
🟡 Main: 37.6 of 100 GB left (62% used)
🟢 Night: 48.2 of 50 GB left (3% used)
⛔ Add-ons: 0.0 of 10 GB left (100% used)

Already passed this cycle (no alerts): Main 50%, Add-ons 100%.
```

| Field | Source |
| --- | --- |
| `07:00` | `summary.after` (config). |
| `50, 75, 90, 100` | `thresholds.default`. |
| `Add-ons alerts at …` | One line per `thresholds.per_bucket` entry; none if empty. |
| cycle line, bucket lines | As in the summary. |
| `Already passed …` | Highest crossed threshold per bucket, bucket order. Line left out if none. |

The forecast line is left out to keep the message short; the next morning summary has it.
**All buckets missing:** bucket block is `No data buckets reported by MySLT.`

---

## Not in v1

Evening heads-up, add-on expiry reminders, recovery notice after a health alert, bill reminders.
