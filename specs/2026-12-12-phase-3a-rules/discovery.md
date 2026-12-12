# Alerting strategy: discussion and decisions

Date: 2026-12-12 · Branch: `phase-3a-rules` · Review and later decisions: [`review.md`](review.md)
(where they differ, `review.md` wins)

This records what was discussed while speccing Phase 3 (Rules) and what was decided. The
Phase 3 spec files (`requirements.md`, `plan.md`, `validation.md`) were written **before** most
of this discussion and still describe the older design (per-bucket `fired` lists, the D10
"bucket restart" rule, Add-ons as one total). They must be rewritten from this file before
building starts.

Status labels used below:

- **Decided:** the account holder chose or confirmed it.
- **Proposed:** Claude recommended it and there was no objection, but it was not explicitly
  confirmed. Confirm before the spec is rewritten.

---

## 1. Decisions from the Phase 3 interview

| # | Topic | Decision | Status |
| --- | --- | --- | --- |
| I1 | Night alert (roadmap 3.4) | Dropped from v1. Move 3.4 to "Later"; remove `night` from `config.yaml` (`buckets` list and the `night:` block); update `mission.md`, `architecture.md` and `message-formats.md` to match. The account has no night bucket (Phase 1 D16), so the rule could never fire. | Decided |
| I2 | Wiring | Phase 3 also wires the plain run: load state → read MySLT → rules → send → save. `--dry-run` prints and never saves state; `--now` forces the summary. New roadmap item 3.7. | Decided |
| I3 | Forecast cycle start | Cycle start = cycle end minus one calendar month, day clamped to month length (31 Dec → 30 Nov). No extra state; works from the first run. | Decided |
| I4 | Build order | Roadmap order (3.1 → 3.2 → 3.3 → 3.5 → 3.6), wiring last. | Decided |
| I5 | Way of working | Tests first in every group; one commit per task group. | Decided |
| I6 | Merge checks | Real fresh run delivers the ✅ set-up message (account holder confirms it looks right); an immediate second real run prints `Nothing to send.`; `--dry-run` from a hand-edited `state.json` shows a threshold alert and a 🔄 reset. | Decided |

---

## 2. What the real SLT replies showed (2026-12-12)

Two extra MySLT endpoints were called from the browser. The replies are summarised here;
the login token, client id and subscriber number are deliberately left out.

### 2.1 Add-ons: `GET /BBVAS/GetDashboardVASBundles?subscriberID=…`

```json
"dataBundle": {
  "package_summary": { "limit": "20.0", "used": "2.1", "volume_unit": "GB" },
  "usageDetails": [
    { "name": "Youth Add-on (7 days)", "limit": "20.0", "remaining": "17.9", "used": "2.1",
      "percentage": 89, "volume_unit": "GB", "expiry_date": "18-Dec",
      "unsubscribable": true, "timestamp": 1797004948000, "subscriptionid": "<masked>" }
  ],
  "reported_time": "12-Dec-2026 07:53 AM"
}
```

- Each add-on is listed separately, with its **own name, limit, used and `expiry_date`**.
- The add-on **renews every 7 days**. `timestamp` = 11 Dec 2026 21:32 SLST (last renewal),
  `expiry_date` = 18 Dec (next renewal). On 6 Dec UsageSummary showed Add-ons 13.4 used; on
  12 Dec it shows 2.1, so the renewal reset `used`.
- To buy the **same** add-on again, the existing one must be unsubscribed first (from the
  account holder).
- There are many add-on types; the account has one today.
- Values are strings (like UsageSummary). `percentage` is the share **remaining** (17.9/20 ≈ 89).

### 2.2 Extra GB: `GET /BBVAS/ExtraGB?subscriberID=…`

```json
"dataBundle": {
  "package_summary": { "limit": 75.0, "used": 68.7, "volume_unit": "GB" },
  "usageDetails": [
    { "name": "Extra GB - 5 GB", "limit": 5.0, "used": 5.0, "remaining": 0.0, "expiry_date": "16-Dec", ... },
    ... 12 more fully used 5 GB packs, expiring 17 Dec … 26 Jan ...
    { "name": "Extra GB - 5 GB", "limit": 5.0, "used": 3.7, "remaining": 1.3, "expiry_date": "27-Jan", ... },
    { "name": "Extra GB - 5 GB", "limit": 5.0, "used": 0.0, "remaining": 5.0, "expiry_date": "27-Jan", ... }
  ]
}
```

- Extra GB is **a stack of 5 GB packs, each with its own expiry date**: 15 packs, 75 GB in
  total, 68.7 used, **6.3 GB left**.
- SLT uses the pack that **expires soonest first** (all early packs are used up).
- When a fully used pack expires, **limit and used drop by the same amount** (6 Dec: 73.7/80;
  12 Dec: 68.7/75). GB left does not change.
- So **"% used" is meaningless for Extra GB**: the summary's `🔴 Extra GB: 6.3 of 80 GB left
  (92% used)` mostly counts old, finished packs, and the % moves whenever a pack expires or one
  is bought.
- Values here are **numbers, not strings** (unlike UsageSummary and VAS). The parser's
  `float()` handles both.
- This endpoint is **not needed** for the decisions below (UsageSummary's
  `extra_gb_data_summary` total is enough). It would only matter for a later "a pack with unused
  data expires soon" reminder.

---

## 3. Problems found in the first Phase 3 design

The first spec kept a list of thresholds already alerted (`fired`) per bucket, cleared once per
billing cycle, and added a D10 "bucket restart" rule that guessed renewals from limit changes
or drops in `used`. Analysis showed five ways to **miss** alerts:

| # | Problem | Example |
| --- | --- | --- |
| P1 | "Highest only" hid the thresholds in between | Add-ons 40% at 14:00, 100% at 15:00 after a 12 GB download: only `⛔ used up` was sent; 50/75/90 never arrived. With a 20 GB add-on, each 25% step is 5 GB, which takes minutes on fibre. |
| P2 | Hourly checks are slow for small buckets | An alert can arrive up to an hour late, after a small bucket is already empty. SLT's own reporting delay comes on top. |
| P3 | A silent restart swallowed real alerts | Resubscribe at 10:05 and use 11 GB by 11:00: the bucket "comes back" at 55% and 50% is marked done without a message. |
| P4 | A renewal never seen | Checks fail around Monday's renewal; by the next check `used` is higher than last week's, so no drop is seen and the whole week's 50/75/90 are missed. |
| P5 | A brief glitch counted as "unsubscribed" | SLT leaves Add-ons out of one reply; the bucket is forgotten, then silently re-baselined when it comes back (same as P3). |

---

## 4. The new alerting strategy

### 4.1 Remember the level, not a list of alerts sent

**Status: Proposed** (fixes P3, P5; reduces P4).

- For every tracked item, store one number, its **level**: how many of its warning points it
  has passed (0 = none).
- Each check computes the current level:
  - **Higher than stored:** send an alert.
  - **Same:** nothing.
  - **Lower** (refill, purchase, new month): store the lower level silently. Warnings are
    re-armed automatically, without working out *why* it went down.
- **Silent only on the very first run** (or after lost state): the set-up message lists what
  is already passed. After that, no level change is ever swallowed.
- A **new period** (Main's month changes; an add-on's renewal date changes) resets that item's
  stored level to 0 **before** comparing, so thresholds already crossed in the new period are
  **sent**, not hidden.

### 4.2 One message lists every threshold crossed since the last check

**Status: Proposed** (fixes P1).

- When one check finds several warning points passed, send **one** message: the headline is
  the most serious one, plus a line naming all of them.
- Example: `⛔ Add-ons used up` + `Passed 50, 75, 90 and 100% since the last check.`
- Not one message per threshold (four pings at once), and not "highest only" (loses
  information).

### 4.3 Check every 30 minutes (Phase 4)

**Status: Proposed** (reduces P2). A note for roadmap 4.1, not Phase 3 work.

| Check every | GitHub Actions minutes/month | Fits free private repo (2,000)? |
| --- | --- | --- |
| 60 min (current plan) | ~750 | yes |
| 30 min | ~1,500 | yes |
| 15 min | ~3,000 | no (needs a public repo) |

---

## 5. Per-bucket rules

| Bucket | Warn on | Warning points | New period when | Data source |
| --- | --- | --- | --- | --- |
| Main | % used | 50, 75, 90, 100 | Main's `expiry_date` changes (e.g. `31-Dec` → `31-Jan`), or Main used drops | UsageSummary (as now) |
| Extra GB | **GB left** | **10, 5, 2, 1, 0** | none: buying a pack raises GB left, which lowers the level and re-arms the warnings | UsageSummary `extra_gb_data_summary` total |
| Add-ons | % used, **per add-on, by name** | 50, 75, 90, 100 (one list for all add-ons) | that add-on's `expiry_date` changes | **GetDashboardVASBundles** (one extra request per check) |
| Bonus | % used | 50, 75, 90, 100 | Main's month changes, or its level drops | UsageSummary |

### 5.1 Extra GB: warn on GB left

**Status: Decided** (warning points 10, 5, 2, 1, 0 GB left; the 1 GB point was added by the
account holder).

- GB left = `limit − used` from `extra_gb_data_summary` (6.3 GB on 12 Dec). Percent is ignored.
- Zones:

  | Zone | GB left | Message when you drop into it |
  | --- | --- | --- |
  | OK | more than 10 | — |
  | Below 10 | 10 → 5 | `🟡 Extra GB: 9.8 GB left (below 10 GB)` |
  | Below 5 | 5 → 2 | `🟠 Extra GB: 4.8 GB left (below 5 GB)` |
  | Below 2 | 2 → 1 | `🔴 Extra GB: 1.8 GB left (below 2 GB)` |
  | Below 1 | 1 → 0 | `🔴 Extra GB: 0.9 GB left (below 1 GB)` |
  | Used up | 0 | `⛔ Extra GB used up` |

- "Below N" means GB left < N; "used up" means GB left = 0.
- **Topping up re-arms the warnings.** Example, confirmed with the account holder:

  | Step | GB left | Zone | Message |
  | --- | --- | --- | --- |
  | Drop under 2 GB | 1.8 | Below 2 | `🔴 Extra GB: 1.8 GB left (below 2 GB)` |
  | Add 1 GB | 2.8 | Below 5 (moved up) | nothing; remembered as above 2 |
  | Drop under 2 GB again | 1.9 | Below 2 | `🔴 Extra GB: 1.9 GB left (below 2 GB)` **again** |

  Adding data but staying under the line (1.8 → 1.95) sends nothing: no line was crossed.
  Adding data never sends a message; the next morning summary shows the new total.
- **A fully used pack expiring** changes nothing (GB left stays the same). **A pack with unused
  data expiring** lowers GB left, and if that crosses a line the normal warning is sent, which
  is correct because data was really lost.
- Big jump: `⛔ Extra GB used up` + `Passed 5, 2, 1 and 0 GB left since the last check.`
- Summary line: `🟡 Extra GB: 6.3 GB left` instead of `🔴 Extra GB: 6.3 of 80 GB left (92% used)`.
  The emoji follows the zone (OK 🟢, below 10 🟡, below 5 🟠, below 2 / below 1 🔴, used up ⛔).
- The set-up message lists `Extra GB alerts at 10, 5, 2, 1, 0 GB left.`

### 5.2 Add-ons: tracked by name, with the renewal date stored

**Status: Decided:** track each add-on by name; store each add-on's renewal date.
**Proposed:** percent warnings, one shared warning list, no "renewed" message.

**Why the renewal date.** The script must know "has this add-on refilled since my last check?"
to restart its warnings. Watching `used` go down works only if a check runs around the renewal.
If checks fail for a day and `used` is higher by the next check, the refill is never seen and a
whole week of warnings is missed (P4). The renewal date can't be fooled: when it changes
(18 Dec → 25 Dec), it is a new week, even if `used` went up. It also lets messages say when the
add-on refills.

**Data.** The add-ons list from `GetDashboardVASBundles` replaces the combined
`vas_data_summary` total. Each `usageDetails[]` entry is one add-on: `name`, `limit`, `used`,
`expiry_date` (the next renewal).

**Warnings.** % used at 50, 75, 90, 100, per add-on, with one list for all add-ons
(`thresholds.addons`), not per name, because SLT can rename products.

```
🟠 Youth Add-on (7 days) passed 75% used
5.0 of 20 GB left. Renews 18 Dec (in 2 days).
```

**Summary.** One line per add-on:

```
🟢 Youth Add-on (7 days): 17.9 of 20 GB left (10% used) · renews 18 Dec
```

**A week, example:**

| When | Used | Renewal date | Message |
| --- | --- | --- | --- |
| Sat 12 Dec | 10.1 / 20 (50%) | 18 Dec | 🟡 passed 50% used · Renews 18 Dec (in 6 days) |
| Mon 14 Dec | 15.2 / 20 (76%) | 18 Dec | 🟠 passed 75% used · Renews 18 Dec (in 4 days) |
| Tue 15 Dec | 18.1 / 20 (90%) | 18 Dec | 🔴 passed 90% used · Renews 18 Dec (in 3 days) |
| Wed 16 Dec | 20 / 20 | 18 Dec | ⛔ used up · Renews 18 Dec (in 2 days) |
| Fri 18 Dec (renews) | 0.1 / 20 | **25 Dec** | nothing; new week, level reset to 0 |
| Sun 20 Dec | 10.3 / 20 (51%) | 25 Dec | 🟡 passed 50% used · Renews 25 Dec (in 5 days) |

**Cases:**

| Case | Behaviour |
| --- | --- |
| One add-on renews | Only that add-on's level resets; the others are unaffected. |
| Checks fail around a renewal; next check already at 60% of the new week | Renewal date changed, so level reset to 0, and `🟡 passed 50%` **is sent**. |
| Big jump in one check | One message, with `Passed 50, 75, 90 and 100% since the last check.` |
| New add-on type subscribed | New name, tracked from level 0; warned normally. |
| Unsubscribed | Name gone from the list, so it is removed from state. No message; left out of the summary. |
| Subscribed again | Name returns with a new renewal date, so it starts from level 0. |
| The add-ons request fails | Add-ons skipped for this check: no add-on alerts; summary shows `Add-ons: not available this time`. State for add-ons is **kept**, not removed (a failed request is not "unsubscribed"). |
| Same name twice at once (unlikely; re-buying needs an unsubscribe first) | Combined into one line: limits and used added, earliest renewal date. |
| First run | Recorded silently; listed in the set-up message. |

**Not done (proposed):** no message when an add-on renews (`🔄 Add-on renewed …`): it would
come every week, and the summary already shows the new total. The alternative of warning
add-ons on GB left (like Extra GB) was offered and not chosen; percent fits a fixed allowance
that refills weekly.

### 5.3 Main and Bonus

- **Main:** % used at 50/75/90/100. New month when its `expiry_date` changes, or Main used
  drops. Then 🔄 `New billing cycle` is sent first and Main's level resets to 0, so thresholds
  already crossed in the new month are alerted in the same run. The forecast line uses Main
  only (I3).
- **Bonus:** % used. Its level resets to 0 on a new month; otherwise a drop in its level
  re-arms it like any other bucket. *(Proposed: follows from 4.1; not discussed separately.)*

---

## 6. State (`state.json`), proposed shape

```json
{
  "cycle": "31-Dec",
  "main_used": 11.9,
  "levels": { "main": 0, "extra_gb": 1, "bonus": 4 },
  "addons": {
    "Youth Add-on (7 days)": { "renews": "18-Dec", "level": 1 }
  },
  "last_summary": "2026-12-12"
}
```

| Field | Meaning |
| --- | --- |
| `cycle` | Main's month end as SLT reports it. A change means a new month. |
| `main_used` | Main used last check. A drop also means a new month. |
| `levels` | Warning points passed per bucket (Main/Bonus: % points; Extra GB: GB-left points). |
| `addons` | Per add-on name: renewal date seen last check, and its level. |
| `last_summary` | Day the last morning summary was sent. |

Replaces the first design's `fired`, `limits` and `used` (D10). `last_ok` and `last_health`
arrive with roadmap 4.3.

## 7. Config (`config.yaml`), proposed shape

```yaml
thresholds:
  default: [50, 75, 90, 100]      # % used: Main, Bonus
  addons: [50, 75, 90, 100]       # % used: every add-on, by name
  gb_left:
    extra_gb: [10, 5, 2, 1, 0]    # GB left: buckets warned and shown by GB left
buckets: [main, extra_gb, addons, bonus]   # display order; no night
```

`thresholds.per_bucket` from the first design is dropped in favour of the keys above.

---

## 8. What changes elsewhere

| Where | Change |
| --- | --- |
| `slt.py` | New `get_vas_bundles()` (same login token, same retry rules as `get_usage`) and a parser that turns the reply into one item per add-on (name, limit, used, renewal date). Add-ons no longer come from `vas_data_summary`. |
| `tests/fixtures/` | New masked fixture from the VAS reply above (`subscriptionid` masked). |
| `message-formats.md` | Extra GB line and GB-left alert; add-on lines by name with `· renews 18 Dec`; `Renews … (in N days)` in add-on alerts; the `Passed … since the last check` line; set-up message lines for add-on and Extra GB warning points; §3 night → "Not in v1". |
| `architecture.md` | State shape (section 6), rules list (level-based, new periods, add-ons by name), the extra MySLT call, no night. |
| `tech-stack.md` | Add `GET /BBVAS/GetDashboardVASBundles` to the MySLT API list. |
| `mission.md` | No night row; thresholds fire once per level crossing, re-armed when a bucket refills. |
| `roadmap.md` | 3.4 → Later; add 3.7 (hourly run); the "Add-on expiry reminders (GetDashboardVASBundles)" Later item is partly pulled in (renewal date). A 30-minute check is noted for 4.1. |
| Phase 3 spec files | Rewrite from this file: D7–D10 and the state/config sections change; the plan gets a task for the VAS read and fixture; validation gets checks for per-add-on alerts and GB-left alerts. |

## 9. Open items

- Confirm the **Proposed** items: level-based memory (4.1), one message per check (4.2),
  30-minute checks for Phase 4 (4.3), add-ons on percent with one shared list and no renewal
  message (5.2), Bonus behaviour (5.3).
- Unseen SLT behaviour: what the add-ons list looks like with **no** add-on (empty list or
  null `dataBundle`), and during the moment of renewal or resubscribe. Run `--dump` (extended
  to include the VAS reply) around the next renewal to confirm.
- SLT's real monthly reset day (I3 assumes one calendar month); the end-of-December reset will
  confirm it.
- **Security:** the browser curl commands shared during the discussion contained a live MySLT
  bearer token and the subscriber number. They are not stored in the repo. Logging out of the
  MySLT website ends that session.
