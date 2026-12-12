# Phase 3a: Rules — Requirements

Branch: `phase-3a-rules` · Roadmap items: 3.0, 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7

Design history: [`discovery.md`](discovery.md) (the alerting discussion and SLT facts) and
[`review.md`](review.md) (27 review issues, each with its decision). Where they differ,
`review.md` wins; this file is the result of both. Phase 3b (add-ons by name, roadmap 3.8–3.9)
gets its own spec after the 18 Dec add-on renewal has been captured.

## Context

Phase 2 ended with the first end-to-end run: `--now` reads MySLT and sends the morning summary
to Telegram. Nothing decides anything yet: `rules.py` and `state.py` are empty, and a plain run
prints `Config OK`. Phase 3a adds the memory (`state.json`), every alert decision for the
buckets in the usage reply, the summary rule with forecast and "Internet left", new-month
detection, a `--dump` that captures every MySLT reply safely, CI, and a plain run that does the
real hourly job by hand before Phase 4 puts it on a schedule.

Guidance: `CLAUDE.md` (house rules, created in this phase), `specs/mission.md` (never spam;
simple over clever; poll at most hourly), `specs/tech-stack.md` (stdlib only, no new
dependencies), `specs/architecture.md` (module boundaries), `specs/message-formats.md` (all
message text; updated first in this phase).

## Facts relied on

| Fact | Evidence |
| --- | --- |
| Main is the usage reply's `usageDetails[]` line named `Standard` (40 GB), with `expiry_date` `DD-MMM` | `tests/fixtures/usage_real.json` |
| Extra GB is one total in `extra_gb_data_summary`; values are strings | `usage_real.json` |
| Extra GB is a stack of 5 GB packs with separate expiries; a fully used pack expiring lowers limit and used equally (GB left unchanged) | ExtraGB reply 12 Dec, `discovery.md` §2.2 |
| SLT uses **Main first, then Extra GB**; internet slows only when **both** are finished | Account holder, `review.md` issue 3 |
| The add-on works only for certain apps and only while Main or Extra GB has data | Account holder, `review.md` issue 3 |
| Add-ons appear as one total in `vas_data_summary`; the add-on renews weekly and `used` resets | `usage_real.json` (13.4 used, 6 Dec) vs add-ons reply (2.1 used, 12 Dec) |
| `reported_time` is in each reply, no timezone; usage format `06-Dec-2026 08:06 PM` | `usage_real.json` |
| **UNKNOWN:** at month end, does Main's date change before `used` resets? | First real reset, 31 Dec (D13 is safe either way) |
| **UNKNOWN:** is `reported_time` the measurement time, and how often does it move? | Go-live (D15) |
| **UNKNOWN:** does SLT ever correct a number slightly upward, or omit a bucket for one reply? | Go-live; accepted risks (D6) |

Per `review.md` issue 2 we design now with these facts and adjust when an unknown is seen.

## Scope

### In

1. **3.0 CI and house rules**
   - `.github/workflows/tests.yml`: `pytest` on push and pull request (D24).
   - `CLAUDE.md` with the house rules; a "Facts relied on" step in the feature-spec skill (D24).
2. **3.4 Dump all replies** (built early so the 18 Dec renewal can be captured)
   - `--dump [usage|addons|extragb]`, all masked, also `subscriptionid` (D17).
3. **3.1 State load/save:** `state.load` / `state.save` (D18).
4. **3.2 Warnings**
   - One shared rule for every bucket (D5) with levels (D6), points (D8), rounding (D9),
     full-story texts (D10), one message per bucket per check (D7), first-run baseline (D11).
   - Parser: no fallback to the package total (D16); `reported_time` read (D15).
   - `message-formats.md` updated first; `config.yaml` new shape (D21).
5. **3.3 Daily summary rule:** once a day after 07:00 or `--now`; "Internet left"; Bonus hidden
   when used up; "Main: not reported" (D12); data age (D15).
6. **3.5 New month:** date changed **and** Main used dropped, 6-hour safety net; one-line 🔄 (D13).
7. **3.6 Forecast line** in the summary (D14).
8. **3.7 Hourly run:** plain run loads state → reads → rules → sends one by one, saving after
   each delivered message (D19, D20); `--dry-run`, `--now`; docs reorganised (D2, D23).

### Out

- Add-ons by name, renewal dates, the add-ons/Extra GB replies in alert logic, same-name add-ons,
  add-on request failures: Phase 3b (roadmap 3.8–3.9; `review.md` issues 15, 16).
- Night alert: roadmap "Later" (D2).
- Health alert, `last_ok`/`last_health`, exit 0 on a failed hourly read: roadmap 4.3. A failed
  read still exits 1 with `Read failed: …`.
- Workflow schedule, Actions cache (`slt-state-<date>-<run number>`, `review.md` issue 20):
  roadmap 4.1–4.2. Checks stay hourly (`review.md` issue 8).
- A "total left" **alert**: not in v1; only the summary line (D12).
- Margins against small corrections, keeping a missing bucket's memory: rejected (D6).
- Changing the feature-spec interview format: kept as is (`review.md` issue 24).

## Decisions

| # | Decision | Why |
| --- | --- | --- |
| D1 | One branch and spec folder; tests first in every group; one commit per task group (plan 1–8). Groups follow the roadmap, except `--dump` (3.4) comes early and the wiring (3.7) comes last. | Interview I4/I5. `--dump` early: the add-on renews on 18 Dec and 3b needs that reply. |
| D2 | **No night alert.** `night` leaves `config.yaml`, `mission.md`, `architecture.md` and `message-formats.md` (§3 → "Not in v1"). | Interview I1; the account has no night bucket (Phase 1 D16). |
| D3 | **Split:** 3a alerts only from the usage reply (Main, Extra GB, Add-ons as one total, Bonus). 3b adds add-ons by name. | `review.md` issue 1. |
| D4 | Design from today's facts; unknowns listed above and revisited when seen. | `review.md` issue 2. |
| D5 | **One shared rule** in `rules.py`: "a measured number crossed a warning point". Each bucket is a row: key, measure (`pct` = % used, or `gb_left`), points (from config), new-period rule. See *Bucket table*. Tests are table-driven; 3b adds rows. | `review.md` issue 19. |
| D6 | **Levels.** A bucket's level = how many of its points are crossed (0 = none). Each check: level **higher** than stored → one alert (D7), store it; **same** → nothing; **lower** → store it silently, so the warnings re-arm. Any rise counts (no margin). A bucket missing from the reply is forgotten (its level removed), **except Main**, whose level is kept (D16). A bucket with no stored level after the first run starts from level 0, so a bucket that comes back can alert at once. | `discovery.md` 4.1; `review.md` issues 11, 13, 14, 17. Accepted risks: an SLT correction or an incomplete reply can repeat a warning; buying Extra GB after it disappeared can send "below 10 GB". |
| D7 | **One message per bucket per check.** If several points were crossed since the last check, the headline is the most serious point and the next line lists them all: `Passed 75, 90 and 100% since the last check.` / `Passed 5, 2, 1 and 0 GB left since the last check.` Buckets in `buckets` order. | `discovery.md` 4.2 (P1: no thresholds hidden), confirmed by the account holder ("short messages, one by one"). |
| D8 | **Points.** Main `[50, 75, 90, 100]` % used; Extra GB `[10, 5, 2, 1, 0]` GB left; Add-ons (one total) `[75, 100]` % used; **Bonus none** (summary only). | `review.md` issues 4, 5, 6. |
| D9 | **Measures.** `pct`: `messages.pct()` (floor, ≤ 99 while data is left, ≤ 100); point `p` crossed when `pct ≥ p`. `gb_left`: GB left **rounded once to 1 decimal**, and that value is used for both the zone and the text; point `p > 0` crossed when `left < p`; point `0` crossed when the raw GB left is `≤ 0` (used up). A raw `0 < left < 0.05` prints `<0.1` and counts as below every point except 0. | `review.md` issue 12. |
| D10 | **Full-story texts:** every alert says what happens next (Main → Extra GB → slowdown; add-on only affects its apps). Exact texts in *Message examples* and `message-formats.md`. | `review.md` issue 3. |
| D11 | **Baseline** when the state is `{}` (first run, or lost or corrupt state): store every bucket's current level, `cycle`, `main_used`; send **only** the ✅ set-up message, whose last line lists what is already passed. If local time ≥ `summary.after`, `last_summary` = today (set-up replaces that day's summary). Also with `--now`. | Mission: no alert burst. message-formats §6. |
| D12 | **Summary** due when (local time ≥ `summary.after` and `last_summary` ≠ today) or `--now`; sending sets `last_summary` = today; it is the last message of a check. Content: header, cycle line, bucket lines in `buckets` order (Extra GB as `6.3 GB left`; **Bonus hidden when it has 0 left**; Main missing → `Main: not reported this time`), then `Internet left: 34.4 GB (Main 28.1 + Extra GB 6.3)` (sum of the two rounded values; no Extra GB → `Internet left: 28.1 GB (Main)`; Main missing → line left out), then the forecast line. No "total left" alert. | Mission: once a day; `review.md` issues 3, 6. |
| D13 | **New month** when Main's `expiry` differs from `state.cycle` **and** Main used < `state.main_used − 0.01`. If the date changed but used did not drop: store `pending_cycle = {expiry, since: now}` and wait; once `now − since ≥ 6 h`, accept anyway. On a new month: Main's level → 0 (then evaluated normally), `cycle` updated, `pending_cycle` cleared, and `🔄 New billing cycle: ends 31 Jan (31 days). Alerts start again.` is sent first. A null `expiry`, or a used drop without a date change, is never a new month (a used drop just lowers the level, D6). | `review.md` issues 7, 10, 17. |
| D14 | **Forecast** (Main only): cycle start = cycle end minus one calendar month, day clamped (31 Dec → 30 Nov, 31 Mar → 28/29 Feb). `rate = used / days_elapsed` (1 decimal), `days_left = remaining / rate`, run-out = `today + floor(days_left)`. Cases and texts as message-formats §1, checked in order: Main missing, cycle end unknown, used up, too early (`days_elapsed < 1`), lasts, runs out early. `rules.forecast` returns a `Forecast` value; `messages.forecast_line` formats it. | Interview I3. |
| D15 | **Data age.** `slt.parse` reads `reported_time` (formats `%d-%b-%Y %I:%M %p` and `%Y-%m-%dT%H:%M:%S`, taken as `Asia/Colombo`; unreadable or missing → `None`). When it is more than 2 hours before the check, the summary header and each alert headline end with ` · as of 11:00` (` · as of 11 Dec, 23:00` if not today). | `review.md` issue 9. |
| D16 | **Parser: no fallback.** Main comes only from the `Standard` line; the fallback to `my_package_summary` (100 GB incl. Free) is removed. Without `Standard`, Main is absent for that check: no Main alerts, Main's level and `main_used` kept, summary `Main: not reported this time`, forecast `📈 No forecast: Main quota not reported.` | `review.md` issue 17: 40 GB and 100 GB must never be mixed. |
| D17 | **`--dump [usage\|addons\|extragb]`** (bare `--dump` = `usage`): `addons` = `GET /BBVAS/GetDashboardVASBundles`, `extragb` = `GET /BBVAS/ExtraGB`, same login, retries and errors as `get_usage`; output through `slt.mask`, which now also masks `subscriptionid`. `--dump` stays incompatible with `--now`/`--dry-run`. Saved replies become fixtures guarded by `tests/test_fixtures.py`. | `review.md` issue 27: never paste browser requests (a live token was pasted on 12 Dec). |
| D18 | **`state.json`** in the working directory (`main(…, state_path=…)` for tests). Missing → `{}`. Corrupt or non-object JSON → `{}` plus `Warning: state.json unreadable, starting fresh` on stderr (leads to a baseline). `save` writes `indent=2`, sorted keys, to `state.json.tmp`, then `os.replace`. | Mission: lost state = baseline, no burst. Atomic write. |
| D19 | **Run order and per-message state.** `rules.run(state, usage, now, config, force_summary=False) -> Result(steps, state)`: pure, never mutates its input; keys it doesn't know (4.3's `last_ok`) survive. Silent updates (lowered levels, forgotten buckets, `main_used`, `pending_cycle`) form the base; then messages in order — 🔄 → alerts (bucket order) → summary — each as a `Step(text, state)` whose state is the base plus the changes of that step and all before it. `state` is the final state (the last step's, or the base). | `review.md` issue 18. |
| D20 | **Wiring.** A plain run needs all six variables; `--dry-run` only the four SLT ones. Plain run: load config and state, read MySLT, `rules.run`, then send steps one by one (Phase 2's 3 quick tries each) and **save each step's state as soon as it is delivered**. On a `TelegramError`: stop, print it, exit 1; unsent messages are rebuilt next run. With no steps, save the final state if it changed. Output `Sent N message(s).` or `Nothing to send.` `--dry-run` prints the steps separated by `---` (or `Nothing to send.`) and never writes `state.json`. `--now` = the same run with `force_summary=True`. Errors exit 1: `Config error: …`, `Read failed: …`, the `TelegramError` text; never a secret. `Config OK` is gone. | `review.md` issue 18. A timeout after Telegram delivered can still cause one rare duplicate. |
| D21 | **Config** (see below): `thresholds.main`, `thresholds.addons` (% used), `thresholds.extra_gb_left` (GB left); `per_bucket`, `default` and `night` removed. `load_config` checks: each list non-empty; % points ints 1–100; GB points numbers ≥ 0; `summary.after` is `HH:MM`; `buckets` only known keys. Otherwise `ConfigError`. | Configuration over code; a typo should fail loud. Flat keys, since each bucket kind has one list. |
| D22 | **Docs: one home per fact.** `mission.md` = what and why; `architecture.md` = modules and boundaries, linking to the latest phase spec for state and rules; `message-formats.md` = the only place for message text; phase specs = detailed decisions. Validation includes a search for removed concepts (`night`). | `review.md` issue 21. |
| D23 | Design discussions live in the phase folder (`discovery.md`, `review.md`); `backlog/` only for unscheduled ideas linked from roadmap "Later". | `review.md` issue 22. |
| D24 | **CI** `.github/workflows/tests.yml`: on push and pull request, Python 3.12, `pip install -r requirements-dev.txt` (it includes `requirements.txt`), `pytest`. **`CLAUDE.md`** with the house rules. **feature-spec skill**: a "Facts relied on" step before the interview and section in the requirements template. | `review.md` issues 23, 25, 26. |
| D25 | **Merge checks:** CI green on the PR; a real fresh run delivers the ✅ set-up message (account holder confirms it reads right); an immediate second run prints `Nothing to send.`; `--dry-run` from hand-edited state shows a Main alert, an Extra GB alert and a 🔄; `--dump addons` and `--dump extragb` print masked JSON. | Interview I6, plus the new parts. |

## Bucket table (3a)

| Key | Label | Measure | Points (config) | New period | In "Internet left" |
| --- | --- | --- | --- | --- | --- |
| `main` | Main | `pct` | `thresholds.main` `[50, 75, 90, 100]` | D13 | yes |
| `extra_gb` | Extra GB | `gb_left` | `thresholds.extra_gb_left` `[10, 5, 2, 1, 0]` | none | yes |
| `addons` | Add-ons | `pct` | `thresholds.addons` `[75, 100]` | none (renewal lowers `used` → level drops, D6) | no |
| `bonus` | Bonus | — | none | — | no |

## Config (`config.yaml`)

```yaml
timezone: Asia/Colombo
thresholds:
  main: [50, 75, 90, 100]          # % used
  addons: [75, 100]                # % used, add-ons total
  extra_gb_left: [10, 5, 2, 1, 0]  # GB left
summary:
  after: "07:00"
health:
  alert_after_hours: 24            # used in 4.3
buckets: [main, extra_gb, addons, bonus]   # display order
```

## State (`state.json`)

```json
{
  "cycle": "31-Dec",
  "pending_cycle": null,
  "levels": { "main": 0, "extra_gb": 1, "addons": 0 },
  "main_used": 11.9,
  "last_summary": "2026-12-06"
}
```

`pending_cycle` is `{"expiry": "31-Jan", "since": "<ISO time>"}` while a new month waits (D13).
`last_ok` and `last_health` arrive with 4.3.

## Message examples (from `usage_real.json`, Sun 6 Dec 2026)

Set-up (fresh state, 07:05). Main 29%, Extra GB 6.3 left (below 10), Add-ons 67%, Bonus used up:

```
✅ SLT usage alerts running
Tracking started (first run, or saved state was lost).
Summary every morning after 07:00. Main alerts at 50, 75, 90, 100% used.
Extra GB alerts at 10, 5, 2, 1, 0 GB left. Add-ons alerts at 75, 100% used.

Cycle ends 31 Dec (25 days)
🟢 Main: 28.1 of 40 GB left (29% used)
🟡 Extra GB: 6.3 GB left
🟡 Add-ons: 6.6 of 20 GB left (67% used)

Internet left: 34.4 GB (Main 28.1 + Extra GB 6.3)
Already passed (no alerts): Extra GB below 10 GB.
```

Morning summary (forecast: started 30 Nov, 6 days, 11.9 GB → 2.0 GB/day; 28.1 GB → 14.2 days → 20 Dec):

```
📊 SLT data · Sun 6 Dec
Cycle ends 31 Dec (25 days)

🟢 Main: 28.1 of 40 GB left (29% used)
🟡 Extra GB: 6.3 GB left
🟡 Add-ons: 6.6 of 20 GB left (67% used)

Internet left: 34.4 GB (Main 28.1 + Extra GB 6.3)
⚠️ At 2.0 GB/day, Main runs out around 20 Dec, 11 days before reset.
```

Alerts:

| Case | Text |
| --- | --- |
| Main point, Extra GB left | `🔴 Main passed 90% used` / `4.0 of 40 GB left · then Extra GB (6.3 GB). Cycle ends 31 Dec (9 days).` |
| Main point, no Extra GB | `🟠 Main passed 75% used` / `10.0 of 40 GB left. Internet slows when Main runs out. Cycle ends 31 Dec (16 days).` |
| Main used up, Extra GB left | `⛔ Main used up` / `Now using Extra GB: 6.3 GB left before slowdown. Cycle ends 31 Dec (9 days).` |
| Main used up, no Extra GB | `⛔ Main used up` / `Internet slowed until 31 Dec, or buy Extra GB.` |
| Several points at once | `⛔ Main used up` / `Passed 75, 90 and 100% since the last check.` / `Now using Extra GB: 6.3 GB left before slowdown. Cycle ends 31 Dec (9 days).` |
| Extra GB point, Main used up | `🔴 Extra GB: 0.9 GB left (below 1 GB)` / `Internet slows when it runs out.` |
| Extra GB point, Main has data | `🟠 Extra GB: 4.8 GB left (below 5 GB)` / `Main still has 28.1 GB left.` |
| Extra GB used up, Main used up | `⛔ Extra GB used up` / `Internet slowed until 31 Dec, or buy a pack.` |
| Extra GB used up, Main has data | `⛔ Extra GB used up` / `Main still has 28.1 GB left.` |
| Add-ons point | `🟠 Add-ons passed 75% used` / `5.0 of 20 GB left. Only add-on apps are affected.` |
| Add-ons used up | `⛔ Add-ons used up` / `Only add-on apps are affected; normal internet continues.` |
| New month | `🔄 New billing cycle: ends 31 Jan (31 days). Alerts start again.` (unknown end: `🔄 New billing cycle. Alerts start again.`) |
| Old data (any headline) | `… · as of 11:00` |

Emoji: `pct` points use the fixed bands (50 🟡, 75 🟠, 90 🔴, 100 ⛔). `gb_left` points: 0 → ⛔,
≤ 2 → 🔴, ≤ 5 → 🟠, otherwise 🟡; the Extra GB summary line uses the emoji of its most serious
crossed point, 🟢 if none. Missing Main in an Extra GB alert → no second line; unknown cycle end
→ the `Cycle ends …` part is left out and `until 31 Dec` becomes `until the cycle resets`.

## Module surface

```python
# state.py
def load(path) -> dict
def save(path, state) -> None

# slt.py (changed)
Usage(buckets, expiry, cycle_end, reported_at)    # reported_at: aware datetime | None (D15)
def get_vas_bundles(session, client_id, token, subscriber_id, sleep=time.sleep) -> dict   # D17
def get_extra_gb(session, client_id, token, subscriber_id, sleep=time.sleep) -> dict      # D17

# rules.py
@dataclass(frozen=True) class Step: text: str; state: dict
@dataclass(frozen=True) class Result: steps: list[Step]; state: dict
@dataclass(frozen=True) class Forecast: kind: str; rate: float | None; run_out: date | None; days_before: int | None
def level(bucket, points, measure) -> int
def cycle_start(cycle_end: date) -> date
def forecast(usage, today: date) -> Forecast
def run(state, usage, now, config, force_summary=False) -> Result

# messages.py (new or changed)
def gb(value) -> float                                   # round once to 1 decimal (D9)
def pct_alert(bucket, points_passed, usage, today, age) -> str
def gb_alert(bucket, points_passed, usage, today, age) -> str
def new_month(cycle_end, today) -> str
def setup(usage, today, config, passed: list[str]) -> str
def forecast_line(fc: Forecast, cycle_end) -> str
def summary(usage, today, order, fc, age) -> str
```

## Open questions

- **Month end (31 Dec):** does Main's date change before `used` resets? D13 handles both; watch
  the first real reset and remove the 6-hour wait only if it's never needed.
- **`reported_time`:** confirm it's the measurement time and how often it moves (D15).
- **Bonus and "Internet left":** Bonus is left out of "Internet left" (unknown whether it counts
  like Main). Revisit if Bonus ever matters.
- **Phase 3b input:** capture `--dump addons` before and after the 18 Dec renewal and save masked
  fixtures; they decide issues 15 and 16.

## Changes during the work

| Item | Change | Why |
| --- | --- | --- |
| Forecast, Main used up on the reset day | Reads `⛔ Main is used up; it resets today.` instead of "0 days before reset" (`message-formats.md`). | "today before reset" read wrongly. |
| Env tests (`tests/test_env.py`) | They no longer expect `Config OK`; they stop at a missing config right after the env check. | A plain run now logs in to MySLT; tests never touch the network. |
