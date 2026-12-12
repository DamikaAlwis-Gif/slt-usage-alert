# Review issues: one by one

Date: 2026-12-12 · Branch: `phase-3a-rules` · Related: [`discovery.md`](discovery.md)

Three reviews (reliability, simplicity / user experience, workflow / process) looked at the
alerting strategy, the specs and the way we work. This file lists every issue they raised.
Each one has a simple explanation, a detailed one with examples, the options, a recommendation,
and a **Decision** line that we fill in as we go through them together.

How we use it: we take the issues in order, one AskUserQuestion round each, and write the
answer into the issue's **Decision** line and the progress table below. When all are decided,
the Phase 3 spec is rewritten from `discovery.md` + this file.

## Progress

| # | Issue | Group | Status | Decision (short) |
| --- | --- | --- | --- | --- |
| 1 | Phase 3 is too big | Scope | **Decided** | Split into 3a + 3b; roadmap replanned |
| 2 | Look at real data before designing | Scope | **Decided** | Design now with today's data, adjust later |
| 3 | Which bucket does SLT use first? | Scope | **Decided** | Main first, then Extra GB; full-story messages + "Internet left" summary line |
| 4 | Extra GB warning points | Messages | **Decided** | Keep 10, 5, 2, 1, 0 GB left |
| 5 | Add-on warning points | Messages | **Decided** | 75, 100 |
| 6 | Bonus alerts | Messages | **Decided** | Summary only; line hidden when used up; no warnings |
| 7 | Length of the 🔄 new-month message | Messages | **Decided** | One line |
| 8 | Check every 30 minutes or every hour | Messages | **Decided** | Hourly |
| 9 | Show how old SLT's data is | Messages | **Decided** | "· as of HH:MM" only when data >2 h old |
| 10 | New period while SLT's numbers lag | Reliability | **Decided** | Date changed AND used dropped (accept after ~6 h) |
| 11 | Small up/down wobbles repeat a warning | Reliability | **Decided** | Any rise counts (no margin) |
| 12 | Shown number and zone disagree | Reliability | **Decided** | Round GB left once to 1 decimal; use it for text and warning |
| 13 | Extra GB disappears when all packs expire | Reliability | **Decided** | Leave it (a warning may follow a purchase) |
| 14 | A one-time glitch wipes an add-on | Reliability | **Decided** | Delete at once (repeat possible after an incomplete reply) |
| 15 | Two add-ons with the same name | Reliability | Deferred | Decide in the Phase 3b spec |
| 16 | The add-ons request fails | Reliability | Deferred | Decide in the Phase 3b spec |
| 17 | "Main used dropped" fakes a new month | Reliability | **Decided** | Covered by issue 10; drop the package-total fallback, skip Main that check |
| 18 | Telegram fails halfway through a run | Reliability | **Decided** | Note after each sent message; stop at first failure |
| 19 | One rule engine for every bucket | Design | **Decided** | One shared rule; buckets are rows |
| 20 | Saving state in the GitHub cache | Phase 4 | **Decided** | Cache, new tag each save: `slt-state-<date>-<run number>` |
| 21 | Docs that disagree with each other | Workflow | **Decided** | One place per fact + pre-merge search for removed things |
| 22 | Where design discussions live | Workflow | **Decided** | With the phase: moved to `specs/2026-12-12-phase-3a-rules/` |
| 23 | A "data check" step in the spec skill | Workflow | **Decided** | Add "Facts relied on" step + section to feature-spec |
| 24 | How interview questions are asked | Workflow | **Decided** | Keep the current skill text |
| 25 | Run tests on GitHub now (CI) | Workflow | **Decided** | Add now, first task of Phase 3a (roadmap 5.2 moved up) |
| 26 | House rules in a CLAUDE.md | Workflow | **Decided** | Add a short CLAUDE.md |
| 27 | Never paste browser requests again | Workflow | **Decided** | `--dump usage|addons|extragb`, masked; early in 3a (roadmap 3.4) |

---

# Scope

## 1. Phase 3 is too big

**Simple:** Phase 3 started as "rules" and has grown to include a new SLT request, add-ons by
name, GB-left warnings and many doc rewrites. Big phases are slow to finish and hard to check.

**Detail:** The roadmap's Phase 3 had 6 small items (state, thresholds, summary, night, reset,
forecast). It now also has: wiring the hourly run (3.7), a second MySLT endpoint
(`GetDashboardVASBundles`), a new parser and fixture, per-add-on state, GB-left rules for Extra
GB, the level-based memory, and rewrites of `mission.md`, `architecture.md`,
`message-formats.md` and `roadmap.md`. Nothing is usable until all of it is done. The add-ons
part is also the least known (we've seen one reply, never a renewal or an empty list).

**Options:**

- **A. Split into 3a and 3b.** 3a: state, level-based warnings for Main / Extra GB (GB left) /
  Bonus / Add-ons (as one total from the usage summary), daily summary, new month, forecast,
  hourly run. 3b: add-ons by name with the extra request and renewal dates. After 3a you
  already have a working alert job; 3b improves add-ons once we've seen real renewal data.
- **B. Keep one Phase 3.** Everything together; one merge at the end.

**Recommendation:** A. You get a working job sooner, and 3b is designed from real data (see 2).

**Decision:** A, split (2026-12-12). Roadmap updated: Phase 3a (3.1, 3.2, 3.3, 3.5, 3.6, 3.7)
and Phase 3b (3.8 add-ons read, 3.9 per-add-on warnings); 3.4 night moved to "Later". The
Phase 3 spec folder becomes the 3a spec and is rewritten once the issues that shape 3a are
decided; 3b gets its own spec later.

## 2. Look at real data before designing

**Simple:** Twice now, a design had to be thrown away when real SLT data arrived (night bucket
in Phase 1, add-ons/Extra GB today). We should look at the data first.

**Detail:** Things the rules depend on that we have never seen:

- what the add-ons reply looks like with **no** add-on (empty list? `dataBundle: null`?);
- what happens **at** a renewal (does the date change first, or `used` first?);
- what happens at the **month end** (does Main's date change before `used` resets?);
- whether SLT's numbers ever **go down a little** and back up (corrections);
- how often `reported_time` actually updates.

**Options:**

- **A. Data check first.** Extend `--dump` to save the usage, add-ons and Extra GB replies
  (masked) and run it a few times a day for 2–3 days, especially around the 18 Dec add-on
  renewal. Then rewrite the spec from what we saw.
- **B. Design now, adjust later.** Write the spec with today's guesses and fix it when
  surprises show up.

**Recommendation:** A. A few days of waiting is cheaper than a third redesign. 3a work that
doesn't depend on these facts (state file, summary rule, forecast) can start in parallel.

**Decision:** B, design now, adjust later (2026-12-12). The 3a spec is written from the data we
have (`usage_real.json`, the 12 Dec add-ons and Extra GB replies); unknowns go in its open
questions and are fixed when real behaviour is seen.

## 3. Which bucket does SLT use first?

**Simple:** Your internet slows down only when **all** the buckets you can use are empty. We
don't know in which order SLT uses them, so a single bucket's warning may not mean much.

**Detail:** On 6 Dec, Extra GB was 92% used while Main was only 30% used. So SLT may use Extra
GB **before** Main, or use them for different things. Example of a warning that doesn't help:
`🟡 Add-ons passed 50% used`, while Main still has 28 GB and nothing will slow down. What you
really want to know might be "**X GB left in total before slowdown**".

**Options:**

- **A. Find out first, then decide.** During the data check (2), dump every few hours and see
  which bucket's `used` moves. Then decide whether to add a "total left" line or alert.
- **B. Add a "total left" line now.** Sum every bucket's GB left into the summary
  (`Total left: 47.7 GB`), no alert on it yet.
- **C. Ignore it for v1.** Per-bucket warnings only.

**Recommendation:** A, then likely B. It's cheap to learn and could change which warnings
matter.

**Facts from the account holder (2026-12-12):**

- SLT uses **Main first, then Extra GB**. (Extra GB was 92% used on 6 Dec because it was used
  last month after Main ran out; packs outlive one month.)
- The **add-on works only for certain apps, and only while Main or Extra GB has data**; it does
  not keep normal internet going on its own.
- Internet **slows down when Main and Extra GB are both finished**.

So the number that matters is **Internet left = Main left + Extra GB left** (6 Dec: 28.1 + 6.3
= 34.4 GB). The add-on is not part of it.

**Decision:** Full-story messages (2026-12-12). Keep the separate warnings (Main by % used,
Extra GB by GB left, add-on by % used), but every message says what happens next, and the
summary gets one line with the number that matters:

```
Internet left: 34.4 GB (Main 28.1 + Extra GB 6.3)
```

| Moment | Message |
| --- | --- |
| Main passes a point | `🔴 Main passed 90% used` / `4.0 GB left · then Extra GB (6.3 GB)` |
| Main used up | `⛔ Main used up` / `Now using Extra GB: 6.3 GB left before slowdown.` |
| Extra GB low (only moves once Main is finished) | `🔴 Extra GB: 0.9 GB left. Internet slows when it runs out.` |
| Extra GB used up | `⛔ Extra GB used up. Internet slowed until 31 Dec, or buy a pack.` |
| Add-on used up | `⛔ Youth Add-on used up. Renews 18 Dec.` (only those apps affected) |

Exact wording is settled in `message-formats.md` when the 3a spec is written. With no Extra GB,
the "then Extra GB" / "Now using Extra GB" parts become "Internet slows when Main runs out".

---

# Messages

## 4. Extra GB warning points

**Simple:** With 10, 5, 2, 1, 0 GB left and about 7 packs bought a month, Extra GB alone could
send 15–28 messages a month.

**Detail:** Extra GB usually sits below 10 GB (you top up 5 GB at a time), so the 10 GB point
rarely means anything. Every top-up re-arms the lower points, so one 5 GB pack can send
"below 5", "below 2", "below 1" and "used up". At fibre speed, 2 GB and 1 GB can be crossed
within minutes of each other. Example of one pack:

| Event | GB left | Message |
| --- | --- | --- |
| Buy pack | 5.3 | — |
| Using | 4.9 | 🟠 below 5 GB |
| Using | 1.9 | 🔴 below 2 GB |
| 10 min later | 0.9 | 🔴 below 1 GB |
| Using | 0 | ⛔ used up |

**Options:**

- **A. Keep `10, 5, 2, 1, 0`** (your earlier decision): most warning, most messages.
- **B. `5, 1, 0`:** about 3 per pack.
- **C. `2, 0`:** about 2 per pack; "nearly out" and "out".

**Recommendation:** B: still warns early enough to buy another pack, a third fewer messages.

**Decision:** A, keep `10, 5, 2, 1, 0` GB left (2026-12-12). Context from issue 3: Extra GB is
only used after Main is finished, so these warnings come only in the last days of a month, when
it is the last data before slowdown. The volume estimate above (15–28/month) assumed Extra GB
was used all month and is too high.

## 5. Add-on warning points

**Simple:** Your 20 GB add-on renews every week, so a 50% warning arrives every week no
matter what. It doesn't tell you anything new.

**Detail:** With 50, 75, 90, 100 you get 4 add-on messages every week (~17 a month). The useful
ones are "nearly out" and "out", together with when it refills:
`⛔ Youth Add-on (7 days) used up. Renews 18 Dec (in 2 days).`

**Options:**

- **A. `50, 75, 90, 100`:** same as Main.
- **B. `75, 100`:** 2 a week.
- **C. `90, 100`:** 2 a week, later warning.

**Recommendation:** B.

**Decision:** B, `75, 100` (2026-12-12). `thresholds.addons: [75, 100]`. The add-on covers only
certain apps and renews weekly, so 2 messages a week is enough.

## 6. Bonus alerts

**Simple:** Bonus is a small 1.7 GB allowance that's already used up. Alerts about it are noise.

**Detail:** Bonus would send up to 4 alerts each month as it fills, and its `⛔ Bonus: 0.0 of
1.7 GB left (100% used)` line is in every summary. A red line every morning trains you to
ignore red.

**Options:**

- **A. Summary only, no alerts.** Bonus still shows in the summary.
- **B. Summary only, and hide the line when it's used up.**
- **C. Alerts like Main.**

**Recommendation:** A (B if the permanent ⛔ line bothers you).

**Decision:** B (2026-12-12). Bonus gets no warnings; it shows in the morning summary only while
it has data left, and its line is hidden when it's used up. It is not part of "Internet left"
(issue 3).

## 7. Length of the 🔄 new-month message

**Simple:** The new-month message lists all buckets, and the next morning summary lists them
again.

**Detail:** Current format (message-formats §4) repeats every bucket line. A one-liner is
enough because the summary follows within hours:
`🔄 New billing cycle: ends 31 Jan (31 days). Alerts start again.`

**Options:**

- **A. One line.**
- **B. Full message with bucket lines** (current format).

**Recommendation:** A.

**Decision:** A, one line (2026-12-12):
`🔄 New billing cycle: ends 31 Jan (31 days). Alerts start again.` With the end date unknown:
`🔄 New billing cycle. Alerts start again.` Replaces message-formats §4.

## 8. Check every 30 minutes or every hour

**Simple:** We talked about checking every 30 minutes for faster warnings, but the mission says
"poll at most hourly", and it doubles the GitHub minutes.

**Detail:** Hourly ≈ 720–750 minutes/month, 30 minutes ≈ 1,440–1,500 (GitHub rounds each run up
to a full minute), out of 2,000 free on a private repo; CI test runs come out of the same
budget. GitHub's scheduled runs are also often 5–30 minutes late, so "30 minutes" is not
really 30.

**Options:**

- **A. Hourly for v1.** Measure real usage during the go-live week (4.4), then decide.
- **B. Every 30 minutes.** Change the mission's "at most hourly" rule.

**Recommendation:** A.

**Decision:** Hourly (2026-12-12). Mission rule "poll at most hourly" stays; ~745 of 2,000 free
minutes/month. Proposal 4.3 in `discovery.md` (30-minute checks) is rejected. Discussed:
30 minutes would fit (~1,490 minutes) but leaves less margin, and SLT may not refresh its numbers
more often than hourly anyway.

## 9. Show how old SLT's data is

**Simple:** SLT's numbers can be a few hours old. A warning might arrive long after the data
was measured, which is confusing.

**Detail:** Every reply has `reported_time` (e.g. `12-Dec-2026 07:53 AM`). Today the parser
ignores it. If SLT's data is 3 hours old, a "below 2 GB" warning may arrive when you're
already out.

**Options:**

- **A. Add "as of 07:53" only when the data is more than ~2 hours old.**
- **B. Always show "as of …".**
- **C. Don't show it.**

**Recommendation:** A: says it only when it matters.

**Decision:** A (2026-12-12). The parser reads `reported_time` (assumed SLST, no timezone given);
when it is more than 2 hours before the check, messages and the summary add `· as of 11:00`
(with the date if it's not today). Three formats seen so far: `06-Dec-2026 08:06 PM` (usage),
`12-Dec-2026 07:53 AM` (add-ons), `2026-12-12T07:53:00` (Extra GB). An unreadable or missing
`reported_time` is ignored (no age shown). Assumption to confirm in go-live: it is the
measurement time.

---

# Reliability

## 10. New period while SLT's numbers lag

**Simple:** At the start of a new month or add-on week, SLT may change the date before it
resets "used". The script would then think it's a new period and alert about the **old** one.

**Detail:** The plan resets a bucket's level to 0 when its date changes. Example on 1 Jan:

| Check | Main date | Main used | What the script does |
| --- | --- | --- | --- |
| 31 Dec 23:00 | 31-Dec | 39.9 / 40 | — |
| 1 Jan 00:05 | **31-Jan** | 39.9 / 40 (not reset yet) | 🔄 new month, level → 0, then **⛔ Main used up · Passed 50, 75, 90, 100%** ❌ |
| 1 Jan 01:05 | 31-Jan | 0.2 / 40 | — |

The same can happen to an add-on (date moves to 25 Dec before `used` resets) and Bonus.

**Options:**

- **A. New period only when the date changed AND used went down.** If the date changed but
  used didn't drop, wait. Also accept it after a long gap (e.g. 6 h) so missed checks around a
  renewal (the original P4 problem) still work.
- **B. Date change alone** (current plan).
- **C. Decide after the data check** (2) shows what SLT really does.

**Recommendation:** A, confirmed by the data check.

**Decision:** A, wait for both (2026-12-12; changed from B after a fuller explanation). A new
month counts only when Main's end date changed **and** Main used went down. If the date changed
but used hasn't dropped, wait; if it still hasn't dropped ~6 hours after the date change was
first seen, accept the new month anyway. Never sends last month's usage as a new-month warning.
Confirm at the first real month end (31 Dec).

## 11. Small up/down wobbles repeat a warning

**Simple:** If SLT corrects a number slightly down and then up again, the script would think
you refilled and warn you a second time.

**Detail:** Levels go down silently and re-arm warnings. Example with Extra GB:

| Check | GB left | Result |
| --- | --- | --- |
| 10:00 | 1.95 | 🔴 below 2 GB |
| 11:00 | 2.05 (SLT correction) | level lowered silently |
| 12:00 | 1.90 | 🔴 below 2 GB **again** ❌ |

**Options:**

- **A. Re-arm only after a clear rise:** GB left up by at least 0.5 GB (Extra GB), or % used
  down by at least 5 points (Main, add-ons). A real top-up (5 GB) or refill always passes.
- **B. Also ignore data older than the last seen `reported_time`.**
- **C. No margin** (current plan).

**Recommendation:** A + B.

**Decision:** C, any rise counts (2026-12-12). No margin and no `reported_time` ordering check.
Accepted risk: if SLT ever corrects a number slightly upward, the same warning may be sent twice.
Revisit if duplicates are seen in go-live.

## 12. Shown number and zone disagree

**Simple:** A message could say "2.0 GB left (below 2 GB)", which looks wrong.

**Detail:** Computer arithmetic gives values like `75.0 − 73.1 = 1.9000000000000057`, and the
message rounds 1.96 to `2.0`. The zone is computed from the raw number, the text from the
rounded one, so they can disagree.

**Options:**

- **A. Round GB left to 0.1 once, then use that same value for the zone and the text.**
  (Main/add-on % already work this way via `messages.pct`.)
- **B. Leave it.**

**Recommendation:** A. A small rule that makes the messages consistent.

**Decision:** A (2026-12-12). GB left is rounded once to 1 decimal (SLT's own precision); that
same value decides the zone and is printed. Raw values carry float junk (`75.0 − 73.7 =
1.2999999999999972`), so some rounding is unavoidable. Keeps the existing `<0.1` display rule
for 0 < left < 0.05 (that value is then "below 1", not "used up").

## 13. Extra GB disappears when all packs expire

**Simple:** When every Extra GB pack has expired, SLT stops reporting Extra GB at all. When you
buy a new pack, the script would see it as "new" and send a warning straight away.

**Detail:** The parser drops a bucket whose limit is 0. Example:

| Event | SLT shows | Script |
| --- | --- | --- |
| Last pack expires | no Extra GB | bucket forgotten |
| You buy 5 GB | Extra GB 5.0 left | "new bucket", level 0 → **🟡 below 10 GB** ❌ |

This breaks "adding data never sends a message".

**Options:**

- **A. Keep Extra GB's memory when it's missing (treat as used up); first appearance after
  that is silent.**
- **B. Any bucket appearing is silent the first time** (applies to all buckets).

**Recommendation:** B: covers Extra GB, Bonus and anything else in one rule.

**Decision:** Leave it (2026-12-12). A bucket that disappears is forgotten; when it comes back it
starts from level 0, so its current zone may be warned straight away (e.g. buying a pack after
all packs expired sends `🟡 Extra GB: 5.0 GB left (below 10 GB)`). This is an accepted exception
to "adding data never sends a message" (`discovery.md` 5.1).

## 14. A one-time glitch wipes an add-on

**Simple:** If SLT leaves the add-on out of one reply by mistake, the script forgets it, and
when it comes back you get all its warnings again.

**Detail:** Plan 5.2 says "name gone → remove from state". Example:

| Check | Add-ons list | Script |
| --- | --- | --- |
| 10:00 | Youth Add-on 92% | level 3 (50, 75, 90 done) |
| 11:00 | empty (glitch) | add-on removed |
| 12:00 | Youth Add-on 92% | new → **"passed 50, 75, 90%"** again ❌ |

**Options:**

- **A. Keep a missing add-on's memory for a few days.** If it comes back with the same renewal
  date, continue where it was; if the date is new, it's a new period.
- **B. Remove immediately, but make reappearance silent** (could hide a real warning after a
  resubscribe).
- **C. Remove immediately** (current plan).

**Recommendation:** A.

**Decision:** C, delete at once (2026-12-12). Consistent with issues 11 and 13: keep it simple.
Accepted risk: an incomplete SLT reply can make a warning repeat. Revisit if seen in go-live.

## 15. Two add-ons with the same name

**Simple:** If you ever have two add-ons with the same name, combining them with "earliest
renewal date" can repeat warnings when the first one renews.

**Detail:** Re-buying the same add-on needs an unsubscribe first, so this is unlikely. But if
it happens: two "Youth Add-on" entries renewing 18 Dec and 21 Dec are merged with date 18 Dec;
on 18 Dec the merged date becomes 21 Dec, so the level resets and the warnings repeat.

**Options:**

- **A. Track each entry separately** (name + renewal date as the key, shown as two lines).
- **B. Combine, using the latest renewal date.**
- **C. Keep the plan** (combine, earliest date). It's unlikely anyway.

**Recommendation:** A, but only in Phase 3b, and decided after the data check shows what SLT
sends.

**Decision:** Deferred to the Phase 3b spec (2026-12-12). Phase 3a reads add-ons as one total.

## 16. The add-ons request fails

**Simple:** The extra request for add-ons can fail on its own. That must not stop Main and
Extra GB warnings, and it shouldn't fail silently forever.

**Detail:** `get_vas_bundles` retries 3 times (2 s and 4 s waits), which makes the run longer.
If SLT changes or removes this endpoint, add-ons would stop alerting and the only sign would be
"Add-ons: not available this time" every morning.

**Options:**

- **A. Catch it separately.** The rest of the run continues; the summary falls back to the
  combined add-ons total from the usage summary; after ~24 h of failures, send one warning
  ("Can't read add-on details").
- **B. Treat it like any read failure:** the whole run fails.

**Recommendation:** A (part of Phase 3b).

**Decision:** Deferred to the Phase 3b spec (2026-12-12). Phase 3a makes no extra request.

## 17. "Main used dropped" fakes a new month

**Simple:** The plan treats "Main used went down" as a new month. A glitch can make it look like
it went down when it didn't.

**Detail:** The parser takes Main from the `Standard` line (40 GB). If that line is missing, it
falls back to the package total (100 GB). One reply without `Standard` gives 12.5 used instead
of 11.9; the next normal reply gives 11.9 again, a "drop", so the script sends a false
🔄 New billing cycle.

**Options:**

- **A. New month only from the date change** (with issue 10's guard). A real drop still
  re-arms Main's warnings through the level rule.
- **B. Keep both triggers** (current plan).

**Recommendation:** A.

**Decision:** (2026-12-12) The false 🔄 is already prevented by issue 10 (a new month needs the
date to change **and** used to drop). For the remaining risk: **remove the parser's fallback to
`my_package_summary`** (100 GB incl. Free). If the `Standard` line is missing, Main is skipped
for that check: no Main warnings, Main's notes in state kept unchanged (not forgotten), summary
line `Main: not reported this time`, forecast `📈 No forecast: Main quota not reported.`, and
the "Internet left" line is left out. Changes Phase 1 behaviour in `slt.parse`.

## 18. Telegram fails halfway through a run

**Simple:** If one run has three messages and the third fails, nothing is saved, so the first
two are sent again next hour, and every hour while Telegram keeps failing.

**Detail:** Architecture says "Telegram send fails → do not save state". With several
messages per run (🔄, alerts, summary), a failure after the first message causes repeats.
Telegram's own retry after a timeout can also deliver the same message twice.

**Options:**

- **A. Save after each successful message.** Each message carries its own state change; a
  failure only repeats the unsent ones.
- **B. Put all alerts of one run into one message**, so there's only one send to fail (the
  summary stays separate).
- **C. Keep the plan** (repeats possible).

**Recommendation:** A.

**Decision:** A (2026-12-12). Messages are sent one by one, in order; each keeps Phase 2's 3
quick tries (2 s, 4 s). Each message carries its own state change, applied and saved as soon as
it arrives. If a message still fails after 3 tries, the check stops; the unsent messages are
rebuilt and sent next hour, in order. Replaces architecture's "Telegram send fails → do not save
state". (A timeout after Telegram already delivered can still cause one rare duplicate.)

---

# Design

## 19. One rule engine for every bucket

**Simple:** Instead of special rules for each bucket, use one rule for all: "a number crossed a
line". Buckets only differ in which number (% used or GB left) and which lines.

**Detail:** Every tracked thing becomes an item with: a key (`main`, `extra_gb`, an add-on
name), a measure (% used or GB left), its warning points, and what marks a new period (Main's
date, an add-on's date, none). One piece of code handles levels, re-arming, margins (11),
new periods (10), missing items (13, 14). Tests become one table of cases, and Phase 3b just
adds add-on items.

**Options:**

- **A. One engine** for all items.
- **B. Separate rules per bucket.**

**Recommendation:** A. Less code, fewer special cases, easier to test.

**Decision:** A (2026-12-12). One shared "number crossed a line" rule in `rules.py`; each bucket
is a row: key, measure (% used or GB left, rounded per issue 12), points (from config), new-period
rule (Main: date changed + used dropped; others: none in 3a). Bonus has no points (summary only).
Tests are table-driven; Phase 3b adds add-on rows.

---

# Phase 4 (decide now, build later)

## 20. Saving state in the GitHub cache

**Simple:** The plan to keep `state.json` in GitHub's cache won't work as written: a cache entry
can't be overwritten, so the first save would win forever.

**Detail:** Facts about `actions/cache`:

- a key can be saved only once, so each save needs a new key (e.g. `slt-state-<run id>`) and
  restore uses the newest with the prefix `slt-state-`;
- a failed upload is only a warning, so the next run could restore older state and repeat
  alerts;
- caches are per branch: a manual run from another branch writes a separate cache;
- if state isn't saved on failed runs, the health alert's "last sent" is never stored, and it
  would repeat every hour (roadmap 4.3);
- unused entries are evicted after 7 days.

**Options:**

- **A. Cache with a new key per save** (`restore` + separate `save` step, save also on failed
  runs, runs only from `main`). Written into `architecture.md` now.
- **B. Store state somewhere else:** a private gist, or a commit to a separate branch. More
  reliable, but needs a token with write access.
- **C. Decide in Phase 4.**

**Recommendation:** A, with a small test workflow early in Phase 4 to prove state survives three
runs.

**Decision:** A, with the tag made of date + run number (2026-12-12). Each check: restore the newest
cache whose key starts with `slt-state-` → run → if `state.json` changed, save it under a new key
`slt-state-<YYYY-MM-DD>-<run number>` (e.g. `slt-state-2026-12-12-101`). The date makes the list
under Actions → Caches readable; GitHub picks the most recently created match on restore.
Remaining Phase 4 details (save on failed runs, runs only from `main`, the 3-run test) go in the
Phase 4 spec. Roadmap 4.2 updated.

---

# Workflow

## 21. Docs that disagree with each other

**Simple:** The same facts are written in several docs, and they fall out of step. "Night" was
dropped in Phase 1 and is still in five places.

**Detail:** `mission.md`, `architecture.md`, `message-formats.md`, `config.yaml` and the
roadmap all describe buckets, state or rules. Each change must be made in all of them, and so
far it hasn't been.

**Options:**

- **A. One owner per fact.** Mission: what and why. Architecture: modules and boundaries,
  linking to the latest phase spec for state and rules. Message formats: the only place for
  text. Plus a validation check: "searching for removed things (e.g. `night`) finds nothing".
- **B. Keep as is**, fix docs in each phase's wrap-up.

**Recommendation:** A.

**Decision:** A (2026-12-12). Mission = what and why; architecture = modules and boundaries,
linking to the latest phase spec for state and rules; message-formats = the only place for
message text; phase specs = detailed decisions. Each phase's validation adds a check that a
search for removed concepts (e.g. `grep -rn night specs/ config.yaml`) finds nothing outside
history. Done as part of the 3a doc updates.

## 22. Where design discussions live

**Simple:** This discussion lives in `backlog/`, which no other doc links to and which isn't
committed yet. The Phase 3 spec doesn't know it exists.

**Options:**

- **A. Keep it with the phase.** Move these files into the phase folder (e.g.
  `specs/<phase>/discovery.md`) so they're committed with the spec; `backlog/` is only for
  unscheduled ideas, each linked from roadmap "Later".
- **B. Keep `backlog/`** for discussions, and link each one from the phase's `requirements.md`.

**Recommendation:** A.

**Decision:** A (2026-12-12). Done: `backlog/2026-12-12-alerting-strategy/alerting-strategy.md` →
`specs/2026-12-12-phase-3a-rules/discovery.md`, and `review-issues.md` → `review.md` (this file).
`backlog/` is removed; it returns only for unscheduled ideas, each linked from roadmap "Later".

## 23. A "data check" step in the spec skill

**Simple:** Make "look at the real data first" (issue 2) a standard step of the feature-spec
skill, so it happens every phase.

**Detail:** Before the interview, the skill lists every SLT fact the phase's rules rely on, and
points to a fixture that proves it or marks it UNKNOWN. Anything UNKNOWN gets a short data
capture before decisions are written. `requirements.md` gets a "Facts relied on" section.

**Options:**

- **A. Add the step to `.claude/skills/feature-spec/SKILL.md` and the template.**
- **B. Do it by hand when needed.**

**Recommendation:** A.

**Decision:** A (2026-12-12). `feature-spec/SKILL.md` gets a step before the interview: list
every real-world fact the phase's rules rely on, each pointing to its evidence (fixture, or the
account holder's statement) or marked UNKNOWN with a suggested capture (`--dump`).
`references/templates.md` gets a "Facts relied on" section in `requirements.md`. The user may
still choose to design with unknowns (as in issue 2). Skill change to be made with the other
workflow changes (issues 24, 26, 27).

## 24. How interview questions are asked

**Simple:** Several times the questions were hard to follow. What worked best were the
timeline tables (step → GB left → message).

**Options:**

- **A. Change the skill:** for any rule question, the briefing is a 3–5 row timeline with real
  numbers and the message each option sends; one question at a time; at the end, read the
  decisions back as scenarios to confirm.
- **B. Keep the current format.**

**Recommendation:** A.

**Decision:** B, keep the current skill text (2026-12-12).

## 25. Run tests on GitHub now (CI)

**Simple:** Tests only run on your machine. A ~10-line GitHub workflow can run them on every
push; the roadmap leaves that to the very end (5.2).

**Options:**

- **A. Move 5.2 to now** (before or at the start of Phase 3). It also proves Python setup on
  GitHub works before Phase 4.
- **B. Keep it in Phase 5.**

**Recommendation:** A. Note: it uses a few minutes of the 2,000 per push.

**Decision:** A (2026-12-12). `.github/workflows/tests.yml` (Python 3.12, install requirements,
`pytest` on push and pull request) is the first task group of Phase 3a; roadmap 5.2 moves into
Phase 3a.

## 26. House rules in a CLAUDE.md

**Simple:** Rules like "tests first", "one commit per group", "mask fixtures", "no secrets"
are re-decided in every phase. A short `CLAUDE.md` would state them once.

**Options:**

- **A. Add a short `CLAUDE.md`** and stop asking these in each interview.
- **B. Keep deciding them per phase.**

**Recommendation:** A.

**Decision:** A (2026-12-12). A short `CLAUDE.md` with the house rules (tests first, one commit
per task group, masked fixtures, secrets only in `.env`/GitHub Secrets, module boundaries,
message text starts in `message-formats.md`, one home per fact, explain simply then with a
timeline before asking). Created with the other workflow changes.

## 27. Never paste browser requests again

**Simple:** To show the add-ons and Extra GB data, browser requests with your live login token
and subscriber number were pasted into chat. The tool should fetch and mask these itself.

**Detail:** `--dump` already masks secrets, but only for the usage reply. Extending it means
you never copy requests out of the browser again. The old browser session should also be
ended (log out of the MySLT website).

**Options:**

- **A. `--dump usage|addons|extragb`** using the same masking (also masks `subscriptionid`),
  plus a fixture test that checks new fixtures for secrets; skill rule "never ask for raw
  browser requests".
- **B. Keep pasting when needed.**

**Recommendation:** A (it's also the tool for the data check, issue 2).

**Decision:** A (2026-12-12). `--dump usage|addons|extragb` (plain `--dump` = `usage`), all through
`slt.mask`, also masking `subscriptionid`; `tests/test_fixtures.py` checks every fixture for
secrets; `CLAUDE.md` rule "never ask for raw browser requests". Built early in Phase 3a as roadmap
3.4 (the number freed by the night alert), so the 18 Dec add-on renewal can be captured for 3b.
The account holder should log out of the MySLT website to end the session whose token was pasted.
