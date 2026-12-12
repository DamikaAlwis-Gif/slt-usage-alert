# Phase 3b: Add-ons by name — Requirements

Branch: `phase-3b-add-ons-by-name` · Roadmap items: 3.8, 3.9

Design history: Phase 3a [`discovery.md`](../2026-12-12-phase-3a-rules/discovery.md) §2.1, §5.2
and [`review.md`](../2026-12-12-phase-3a-rules/review.md) issues 15, 16. Where they differ from
this file, this file wins (interview of 12 Dec).

## Context

Phase 3a alerts on add-ons as **one total** (`vas_data_summary` in the usage reply), with no name
and no renewal date, and `--dump addons` already fetches the add-ons list
(`GET /BBVAS/GetDashboardVASBundles`). Phase 3b reads that list on every check, tracks and shows
each add-on by name with "renews in N days", and keeps the run going when only that extra
request fails. It comes before Phase 4 so that go-live is one upgrade (D12).

Guidance: `CLAUDE.md` (only `rules.py` decides, only `messages.py` writes text, I/O only in
`slt.py`/`main.py`), `specs/mission.md` (never spam; simple over clever), `specs/tech-stack.md`
(stdlib only), `specs/architecture.md` (buckets, module boundaries), `specs/message-formats.md`
(changed first, D11).

## Facts relied on

| Fact | Evidence |
| --- | --- |
| The add-ons reply lists each add-on in `dataBundle.usageDetails[]` with `name`, `limit`, `used`, `remaining`, `volume_unit`, `expiry_date` (`DD-MMM`, no year), `timestamp` (ms), `subscriptionid`; values are strings | `tests/fixtures/addons_real.json` (12 Dec) |
| `percentage` is % **left** (82 = 16.4 of 20), not % used; we ignore it as before | `addons_real.json` |
| `dataBundle.package_summary` is the total of all add-ons | `addons_real.json` (20.0 / 3.6, one add-on) |
| The account has one add-on: `Youth Add-on (7 days)`, 20 GB, renews weekly; `expiry_date` `18-Dec` = next renewal; `timestamp` = 11 Dec 21:32 SLST = last renewal (7 days earlier) | `addons_real.json`; Phase 3a `discovery.md` §2.1 |
| The add-on works only for certain apps, never affects normal internet | Account holder, Phase 3a `review.md` issue 3 |
| Buying the same add-on again needs an unsubscribe first, so two with the same name are unlikely | Account holder, Phase 3a `discovery.md` §2.1 |
| The usage reply also carries the add-ons total (`vas_data_summary`) | `tests/fixtures/usage_real.json` |
| **F1:** at renewal the add-on shows `used` back to 0 and `expiry_date` 7 days later (`18-Dec` → `25-Dec`) | Account holder, 12 Dec (plan 5) |
| **F2:** no gap: the renewed numbers appear right at the renewal time | Account holder, 12 Dec |
| **F3:** the name stays the same (`Youth Add-on (7 days)`) | Account holder, 12 Dec |
| **F4:** the renewal happens at the same time of day as the last one (~21:32, the `timestamp`) | Account holder, 12 Dec; `addons_real.json` |
| **F5:** `vas_data_summary` equals the list's total at the same moment (both 20.0 / 3.6, same `reported_time` `12-Dec-2026 12:47 PM`), so the fallback line shows the same numbers | `--dump usage` and `--dump addons` back to back, 12 Dec 12:47 (plan 5.1); not saved as fixtures, nothing new in them |
| **F6:** a used-up add-on stays listed as 20 of 20 until it renews | Account holder, 12 Dec |
| **UNKNOWN:** is an unsubscribed add-on removed from the list? | Only if it happens; D4 handles it (forgotten) |

F1–F6 confirm D3 (re-arm when `used` drops): the renewal is a plain drop from 20 to 0 used.

## Scope

### In

1. **Message formats first** (D11): add-on lines and alerts by name with "renews in N days",
   the fallback line, the "Can't read add-on details" warning, set-up "Already passed" by name.
2. **3.8 Add-ons read**
   - `slt.parse_addons(data, today)` → one `Bucket` per add-on, key `addon:<name>`, with its
     renewal date (D1, D2, D5).
   - `main.py` reads the list after the usage reply on every plain run and `--dry-run`; a failure
     of that request alone does not fail the run (D6).
3. **3.9 Per-add-on warnings**
   - Each add-on is a row in the shared warning rule, points `thresholds.addons` `[75, 100]`
     (D3, D7); re-armed when its `used` drops (D3); forgotten when it leaves the list (D4).
   - No renewal message (D8). No special handling of 3a's `levels.addons` (D9).
4. **Add-ons read failure:** fallback to the usage total, no add-on alerts while failing, one
   warning per 24 h of failures (D6, D10).
5. **Renewal check on real data:** captures on 18–19 Dec become fixtures and tests (D13).

### Out

- A message when an add-on renews (D8).
- Add-on alerts from the usage total while the list fails (D6).
- Error category in the add-ons warning; failure categories come with the health alert (roadmap 4.3).
- Add-on expiry reminders ("renews tomorrow, 4 GB unused"): roadmap "Later".
- Workflow, cache, health alert, go-live: Phase 4.
- Per-name thresholds: one list for all add-ons, since SLT can rename products (D7).

## Decisions

| # | Decision | Why |
| --- | --- | --- |
| D1 | **One bucket per add-on.** `parse_addons` turns each `usageDetails[]` entry into a `Bucket(key="addon:<name>", label=<name>, limit_gb, used_gb, renews=<date or None>)`; MB→GB, null or zero-limit entries skipped, as in Phase 1. `Bucket` gets an optional `renews: date \| None = None`. Name trimmed; SLT's text kept as is (`Youth Add-on (7 days)`). | Interview Q1 ("separately"). Reuses the 3a `Bucket` and the shared rule (3a D5). |
| D2 | **Same-name add-ons are separate lines** (follow-up D4: `#2` label). Entries sharing a name are sorted by renewal date (unknown last); the 2nd gets key `addon:<name> #2` and label `<name> #2`, and so on. | Interview Q1. **Accepted risk:** when the earlier one renews, the order can swap and one warning may repeat. Unlikely: re-buying needs an unsubscribe first. |
| D3 | **Renewal = `used` drops.** No new rule: the 3a level rule (3a D6) lowers the level silently when % used falls, so the 75/100 warnings re-arm. The renewal date is shown only, never compared. | Interview Q4. Can't send a false "used up" if SLT moves the date before resetting `used` (F1/F2 unknown). |
| D4 | **Add-on missing from a successful list → forgotten** (level removed), like any non-Main bucket (3a D6). If it comes back it starts at level 0. | Unsubscribed is gone; consistent with 3a. Covers F6 either way. |
| D5 | **Renewal year:** `DD-MMM` gets the **next date on or after today** (`01-Jan` on 28 Dec → 1 Jan next year). Unreadable → `renews=None`, the suffix is left out. | Follow-up interview D1. **Accepted risk:** if SLT still shows `18-Dec` on 19 Dec, the line reads `renews in 364 days (18 Dec)` until SLT updates it. |
| D6 | **Add-ons request fails alone** (any `SltError` from `get_vas_bundles` or `parse_addons`; login and usage failures still fail the run): the run continues. Main, Extra GB and summary as usual. Add-ons fall back to the usage total (`Bucket("addons", "Add-ons", …)`) shown as `… · details not available`; **no add-on alerts** that check; every `addon:*` level is **kept** (a failed read is not "unsubscribed"). `main.py` prints `Add-ons read failed: <error>` on stderr (no secret, `_scrub` as today). | Interview Q2 (continue) and Q2b (wait for the list: an alert can be ~1 h late, never doubled). |
| D7 | **Points:** `thresholds.addons` `[75, 100]` % used, one list for every add-on. Texts say only add-on apps are affected. | Interview Q3. Supersedes discovery §5.2's `[50, 75, 90, 100]`. |
| D8 | **No renewal message.** The next summary shows the refilled add-on. | Interview Q5. A weekly refill is expected, not news (~52 messages a year saved). |
| D9 | **No migration.** On the first 3b run the old `levels.addons` is dropped and each `addon:*` starts at level 0, so a point already passed under 3a alerts **once more**. | Interview Q7. **Accepted risk:** e.g. add-on at 80% on upgrade → `🟠 … passed 75% used` again. |
| D10 | **"Can't read add-on details" warning** (follow-up D3). State `addons_failure = {"since": <iso>, "warned": <iso or null>}`: set `since` on the first failed check; when `now − since ≥ health.alert_after_hours` (24 h) and (`warned` is null or `now − warned ≥ 24 h`), send the warning and set `warned`. A successful list removes `addons_failure`; no recovery message. Sent after alerts, before the summary. | Interview Q2. Reuses the 24 h knob of the health alert so there is one setting. |
| D11 | **Texts** (exact in *Message examples*; `message-formats.md` changed first). Add-on line `🟢 Youth Add-on (7 days): 16.4 of 20 GB left (18% used) · renews in 6 days (18 Dec)`; `renews tomorrow (18 Dec)`, `renews today (18 Dec)` (follow-up D2); no date → no suffix. Alert headlines carry the same suffix, before ` · as of …`. Set-up "Already passed" names the add-on (`Youth Add-on (7 days) 75%`). | Interview Q6 ("name + days left"). |
| D12 | **Order:** build now from the 12 Dec reply; check against the 18 Dec renewal before merge. Phase 3b merges before Phase 4 starts. | Interview P1, P2. |
| D13 | **Merge checks:** `pytest` green including a renewal replay built from the account holder's description (F1–F6); a real `--dry-run` shows the named add-on line; the account holder confirms the texts. | Interview V1, changed 12 Dec (see *Changes during the work*). |
| D14 | One branch, tests first in every group, one commit per task group. | `CLAUDE.md`. |

## Bucket table (3b)

| Key | Label | Measure | Points | New period | Kept when missing |
| --- | --- | --- | --- | --- | --- |
| `main` | Main | `pct` | `thresholds.main` | new month (3a D13) | yes |
| `extra_gb` | Extra GB | `gb_left` | `thresholds.extra_gb_left` | — | no |
| `addon:<name>` | `<name>` | `pct` | `thresholds.addons` `[75, 100]` | none: `used` drop re-arms (D3) | no, except while the list fails (D6) |
| `addons` | Add-ons | — (fallback only, no alerts) | none | — | — |
| `bonus` | Bonus | — | none | — | no |

`buckets: [main, extra_gb, addons, bonus]` stays: `addons` means "the add-ons", named when the
list was read, the total otherwise. Named add-ons appear in list order (after D2's sort).

## Config (`config.yaml`)

No new keys. Only the comment on `thresholds.addons` changes:

```yaml
  # Add-ons: % used, for each add-on by name. Re-armed when its used drops (weekly renewal).
  addons: [75, 100]
```

## State (`state.json`)

```json
{
  "cycle": "31-Dec",
  "pending_cycle": null,
  "levels": { "main": 1, "extra_gb": 1, "addon:Youth Add-on (7 days)": 1 },
  "main_used": 21.4,
  "last_summary": "2026-12-19",
  "addons_failure": { "since": "2026-12-21T10:05:00+05:30", "warned": null }
}
```

`addons_failure` is absent when the last list read worked.

## Message examples

Summary, list read (19 Dec 07:05); the line replaces 3a's `Add-ons` line:

```
🟢 Youth Add-on (7 days): 16.4 of 20 GB left (18% used) · renews in 6 days (25 Dec)
```

Summary, list failed:

```
🟡 Add-ons: 6.6 of 20 GB left (67% used) · details not available
```

| Case | Message |
| --- | --- |
| Point | `🟠 Youth Add-on (7 days) passed 75% used · renews in 3 days (18 Dec)` / `5.0 of 20 GB left. Only add-on apps are affected.` |
| Used up | `⛔ Youth Add-on (7 days) used up · renews tomorrow (18 Dec)` / `Only add-on apps are affected; normal internet continues.` |
| List failing 24 h | `⚠️ Can't read add-on details` / `Failing since Mon 21 Dec, 10:05.` / `Add-ons show the total only; Main and Extra GB alerts continue.` |

## Interfaces

```python
# slt.py
@dataclass(frozen=True)
class Bucket: ...; renews: date | None = None                       # D1
def parse_addons(data, today) -> list[Bucket]                       # D1, D2, D5

# main.py
def read_usage(env, today) -> Usage   # usage + add-on buckets; Usage.addons_failed: bool (D6)

# rules.py: unchanged signature; addon:* rows, fallback, addons_failure (D3, D4, D6, D10)
# messages.py: renews_suffix(bucket, today), addons_failing(since) (D10, D11)
```

## Open questions

- Unsubscribing an add-on has not been seen; D4 forgets it.
- Go-live (Phase 4) will show the first real renewal in the run logs; if it differs from F1–F4,
  D3 is revisited then.

## Changes during the work

- **Group 2/3 split:** `main.py` reads the add-ons list in groups 3–4, not 2, so every commit
  keeps a working summary (plan 2.2).
- **D5 year rule:** "next date on or after today" (follow-up interview), not "closest to today"
  as first written.
- **D13 merge check (12 Dec):** the 18–19 Dec `--dump addons` captures were replaced by the
  account holder's description of the renewal (F1–F6), which they know from the account. The
  plan 5 replay test is built from `addons_real.json` with those changes applied, instead of
  captured fixtures. Merge no longer waits for 18 Dec.
