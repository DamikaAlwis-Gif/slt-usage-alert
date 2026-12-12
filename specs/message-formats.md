# Message formats

How every Telegram message looks and where each value comes from. This file is the only home
for message text: change it first, then `slt_alert/messages.py`. Decisions behind each format
are in `specs/2026-12-12-phase-3a-rules/requirements.md` (D-numbers below refer to it) and, for
add-ons by name, `specs/2026-12-12-phase-3b-add-ons-by-name/requirements.md` (marked 3b D…).

## General rules

| Topic | Rule |
| --- | --- |
| Formatting | Plain text, no `parse_mode`. Line breaks and emoji only. |
| Language | Short, no greeting, no sign-off. The first line says what the message is about. |
| Messages | Each alert is its own short message (1–3 lines); the summary is the only long one. |
| GB values | GB left is rounded **once** to 1 decimal and that value is used for both the text and the warning (`37.6 GB`) (D9). Limits drop a trailing `.0` (`100 GB`, `1.7 GB`). MB values are converted to GB by the parser. |
| Tiny remainder | `0 < left < 0.05` shows as `<0.1 GB`, so it never reads `0.0 GB` while data is left. |
| Used up | GB left `≤ 0` shows `0.0 GB` and ⛔. |
| % used | `used / limit × 100`, rounded down, capped at 100, and at most 99 while any data is left (SLT's own `percentage` field is ignored). |
| Dates | Local SLST. Day + short month: `31 Dec`. With weekday for "today": `Sat 5 Dec`. Times 24 h `07:05`. |
| Days left | `26 days`, `1 day`, `today`. |
| Bucket order | `buckets` in `config.yaml`: Main, Extra GB, Add-ons, Bonus. Add-ons are listed by name, in SLT's order (same-name ones by renewal date). |
| Old data | When SLT's `reported_time` is more than 2 h before the check, the summary header and every alert headline end with ` · as of 11:00` (` · as of 11 Dec, 23:00` if not today) (D15). |

### Status emoji

% used (Main, Add-ons, and the summary lines for them and Bonus), fixed bands:

| % used | 0–49 | 50–74 | 75–89 | 90–99 | 100 |
| --- | --- | --- | --- | --- | --- |
| Emoji | 🟢 | 🟡 | 🟠 | 🔴 | ⛔ |

GB-left points (Extra GB): point `0` ⛔, `≤ 2` 🔴, `≤ 5` 🟠, otherwise 🟡. The Extra GB summary
line uses the emoji of its most serious crossed point, 🟢 if none is crossed.

### Bucket lines (summary and set-up)

```
🟡 Main: 37.6 of 100 GB left (62% used)        ← % buckets: Main, add-ons, Bonus
🟡 Extra GB: 6.3 GB left                        ← Extra GB: GB left only (no misleading %)
🟢 Youth Add-on (7 days): 16.4 of 20 GB left (18% used) · renews in 6 days (25 Dec)
```

**Add-ons** (3b D1, D11): one line per add-on, named as SLT names it, with a renewal suffix:

| Renewal date | Suffix |
| --- | --- |
| 2 or more days ahead | ` · renews in 6 days (25 Dec)` |
| tomorrow | ` · renews tomorrow (25 Dec)` |
| today | ` · renews today (25 Dec)` |
| not reported or unreadable | none |

The renewal date is SLT's `expiry_date` (`25-Dec`), read as the next such date on or after today
(3b D5). Two add-ons with the same name: the second is labelled `Youth Add-on (7 days) #2`
(3b D2). When the add-on list could not be read, one total line replaces the named lines
(3b D6): `🟡 Add-ons: 6.6 of 20 GB left (67% used) · details not available`.

- A bucket SLT doesn't report is left out, except **Main**: `Main: not reported this time` (D16).
- **Bonus** is shown only while it has data left; at 0 its line is left out (D12).
- No bucket at all: the block is the single line `No data buckets reported by MySLT.`

### Internet left (summary and set-up)

Internet slows only when Main **and** Extra GB are both finished (SLT uses Main first), so:

```
Internet left: 34.4 GB (Main 28.1 + Extra GB 6.3)
```

The sum of the two rounded values. No Extra GB bucket: `Internet left: 28.1 GB (Main)`. Main
not reported: the line is left out. Add-ons and Bonus are not part of it.

---

## 1. Morning summary

Sent once a day, first check at or after `summary.after` (07:00), or with `--now`.

```
📊 SLT data · Sun 6 Dec
Cycle ends 31 Dec (25 days)

🟢 Main: 28.1 of 40 GB left (29% used)
🟡 Extra GB: 6.3 GB left
🟡 Youth Add-on (7 days): 6.6 of 20 GB left (67% used) · renews in 6 days (12 Dec)

Internet left: 34.4 GB (Main 28.1 + Extra GB 6.3)
⚠️ At 2.0 GB/day, Main runs out around 20 Dec, 11 days before reset.
```

**Cycle end unknown:** the cycle line reads `Cycle end date not reported` and the forecast is
`📈 No forecast: cycle end date not reported.` **No buckets:** the block is
`No data buckets reported by MySLT.` and the Internet-left and forecast lines are left out.

### Forecast line

From **Main** only: cycle start = cycle end minus one calendar month (day clamped: 31 Dec →
30 Nov, 31 Mar → 28/29 Feb); `rate = main.used_gb / days_elapsed`,
`days_left = main.remaining_gb / rate`, run-out = `today + floor(days_left)`.
Worked example: ends 31 Dec, started 30 Nov, on 19 Dec 62.4 of 100 used → 3.3 GB/day; 37.6 left
→ 11.4 days → 30 Dec, 1 day before reset.

| Case | Condition | Text |
| --- | --- | --- |
| Main missing | no `main` bucket | `📈 No forecast: Main quota not reported.` |
| Cycle end unknown | no `expiry_date` | `📈 No forecast: cycle end date not reported.` |
| Already used up | `main.remaining_gb == 0` | `⛔ Main is used up, 3 days before reset.` On the reset day: `⛔ Main is used up; it resets today.` |
| Too early | `days_elapsed < 1` | `📈 Too early to forecast (first day of the cycle).` |
| Lasts | run-out on/after the reset date, or `used == 0` | `📈 On track: at 1.1 GB/day, Main lasts until reset (31 Dec).` |
| Runs out early | run-out before the reset date | `⚠️ At 3.3 GB/day, Main runs out around 30 Dec, 1 day before reset.` |

`rate` has 1 decimal. "N days before reset" = `cycle_end − run_out_date`; `1 day` for one.

---

## 2. Alerts

Sent when a bucket crosses a warning point it was not past at the last check (D6). One message
per bucket per check, in bucket order. The headline names the most serious point crossed; when
more than one was crossed since the last check, the second line lists them all (D7):

```
Passed 75, 90 and 100% since the last check.
Passed 5, 2, 1 and 0 GB left since the last check.
```

Every alert says what happens next (D10). `Cycle ends …` is left out when the cycle end is
unknown, and `until 31 Dec` becomes `until the cycle resets`.

### Main (% used: 50, 75, 90, 100)

| Case | Message |
| --- | --- |
| Point, Extra GB left | `🔴 Main passed 90% used` / `4.0 of 40 GB left · then Extra GB (6.3 GB). Cycle ends 31 Dec (9 days).` |
| Point, no Extra GB left | `🟠 Main passed 75% used` / `10.0 of 40 GB left. Internet slows when Main runs out. Cycle ends 31 Dec (16 days).` |
| Used up, Extra GB left | `⛔ Main used up` / `Now using Extra GB: 6.3 GB left before slowdown. Cycle ends 31 Dec (9 days).` |
| Used up, no Extra GB left | `⛔ Main used up` / `Internet slowed until 31 Dec, or buy Extra GB.` |

### Extra GB (GB left: 10, 5, 2, 1, 0)

"Below N" means GB left < N; "used up" means GB left is 0. The second line depends on Main:

| Case | Message |
| --- | --- |
| Point, Main has data | `🟠 Extra GB: 4.8 GB left (below 5 GB)` / `Main still has 28.1 GB left.` |
| Point, Main used up | `🔴 Extra GB: 0.9 GB left (below 1 GB)` / `Internet slows when it runs out.` |
| Used up, Main has data | `⛔ Extra GB used up` / `Main still has 28.1 GB left.` |
| Used up, Main used up | `⛔ Extra GB used up` / `Internet slowed until 31 Dec, or buy a pack.` |

Main not reported: no second line.

### Add-ons, by name (% used: 75, 100)

Each add-on warns on its own (3b D1, D7). An add-on works only for certain apps, so it never
affects normal internet. The headline carries the renewal suffix from *Bucket lines*, before any
` · as of …`:

| Case | Message |
| --- | --- |
| Point | `🟠 Youth Add-on (7 days) passed 75% used · renews in 3 days (18 Dec)` / `5.0 of 20 GB left. Only add-on apps are affected.` |
| Used up | `⛔ Youth Add-on (7 days) used up · renews tomorrow (18 Dec)` / `Only add-on apps are affected; normal internet continues.` |

No message when an add-on renews (3b D8): its warnings re-arm silently when its used drops (3b D3).
While the add-on list can't be read, no add-on alerts are sent (3b D6).

Bonus never alerts (summary only).

---

## 3. Night data available

Not in v1: the account has no night bucket (roadmap "Later").

---

## 4. New billing cycle

Sent first in the check where a new month is detected (D13):

```
🔄 New billing cycle: ends 31 Jan (31 days). Alerts start again.
```

Cycle end unknown: `🔄 New billing cycle. Alerts start again.` The next summary has the details.

---

## 5. Health alert

Decided by `rules.py` on a check whose MySLT read failed (Phase 4 D2): sent when the last
successful read (or, if there was none, the first failed check) is at least
`health.alert_after_hours` (24 h) ago, then at most once per 24 h while reads keep failing. The
first failed check sends nothing. No message when reads work again.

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
| `login rejected` | The failure's kind from `slt.py` (Phase 4 D4), in words: `login` → `login rejected`, `gateway` → `MySLT gateway error`, `timeout` → `timeout`, `unexpected` → `unexpected response`. Never the raw body or a secret. |

Never read successfully: the second line becomes `No successful read since setup.`

---

## 6. First-run "set up"

Sent instead of everything else on a check with no state (first run, or the saved state was
lost). Points already passed are recorded without alerts (D11).

```
✅ SLT usage alerts running
Tracking started (first run, or saved state was lost).
Summary every morning after 07:00. Main alerts at 50, 75, 90, 100% used.
Extra GB alerts at 10, 5, 2, 1, 0 GB left. Add-ons alerts at 75, 100% used.

Cycle ends 31 Dec (25 days)
🟢 Main: 28.1 of 40 GB left (29% used)
🟡 Extra GB: 6.3 GB left
🟡 Youth Add-on (7 days): 6.6 of 20 GB left (67% used) · renews in 6 days (12 Dec)

Internet left: 34.4 GB (Main 28.1 + Extra GB 6.3)
Already passed (no alerts): Extra GB below 10 GB.
```

| Field | Source |
| --- | --- |
| `07:00` | `summary.after`. |
| alert points | `thresholds.main`, `thresholds.extra_gb_left`, `thresholds.addons`, for the buckets in `buckets`. |
| `Already passed …` | Most serious crossed point per bucket, bucket order: `Main 50%`, `Extra GB below 10 GB`, `Extra GB used up`, `Youth Add-on (7 days) 100%`. Line left out if none. |

No forecast line; the next morning summary has it.

---

## 7. Can't read add-on details

Sent when the add-on list request has failed on every check for `health.alert_after_hours`
(24 h), at most once per 24 h, after the alerts and before the summary (3b D10):

```
⚠️ Can't read add-on details
Failing since Mon 21 Dec, 10:05.
Add-ons show the total only; Main and Extra GB alerts continue.
```

| Field | Source |
| --- | --- |
| `Mon 21 Dec, 10:05` | `state.addons_failure.since` in local time: the first check whose list read failed. |

No error reason (it is in the run log as `Add-ons read failed: …`) and no recovery message.

---

## Run report (not sent)

One line per plain run, appended to the GitHub Actions run page (`$GITHUB_STEP_SUMMARY`) when
that variable is set; never sent to Telegram (Phase 4 D11). For reading during the go-live week.

Read worked: the alerting buckets in `buckets` order, then the count of delivered messages:

```
Main 62% used · Extra GB 8.4 GB left · Youth Add-on (7 days) 18% used · sent 0 messages
```

Read failed:

```
Read failed: login rejected · sent 1 message
```

| Field | Source |
| --- | --- |
| `Main 62% used` | % used as in *General rules*, for Main and each add-on by name (`Add-ons` when only the total is known). |
| `Extra GB 8.4 GB left` | GB left as in *General rules*. |
| `login rejected` | The same words as §5's last error. |
| `sent 0 messages` | Messages delivered this run: `1 message`, otherwise `N messages`. |

Buckets SLT didn't report are left out; Bonus is never shown.

---

## Not in v1

Night data alert, evening heads-up, add-on expiry reminders, recovery notice after a health
alert, bill reminders, a message when an add-on renews.
