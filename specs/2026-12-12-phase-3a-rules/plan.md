# Phase 3a: Rules — Plan

Branch: `phase-3a-rules`. See `requirements.md` for scope and decisions, `validation.md` for the
merge checklist. Each group ends with something that runs or a passing test, and with its own
commit. Tests are written first in every group (D1). Rule tests build `Usage`/`Bucket` values by
hand and pass a fixed, aware `now` in `Asia/Colombo`; no test touches the network.

## 1. CI and house rules (roadmap 3.0)

1.1 Add `.github/workflows/tests.yml`: on `push` and `pull_request`; `ubuntu-latest`;
    `actions/setup-python` with 3.12 and pip cache; `pip install -r requirements-dev.txt`;
    `pytest`; `timeout-minutes: 5` (D24).
1.2 Add `CLAUDE.md` (≈15 lines): tests first and one commit per task group; masked fixtures, no
    secrets in repo/commits/output; never ask for raw browser requests, use `--dump`; module
    boundaries (only `rules.py` decides, only `messages.py` writes text, I/O in `slt.py`,
    `telegram.py`, `state.py`, `main.py`); message text changes start in `message-formats.md`;
    one home per fact (D22); explain decisions simply, then with a real-number timeline.
1.3 Feature-spec skill: in `.claude/skills/feature-spec/SKILL.md`, add a step before the
    interview: "list every real-world fact the phase's rules rely on, with its evidence
    (fixture or the user's statement) or UNKNOWN plus a suggested `--dump` capture"; in
    `references/templates.md`, add a "Facts relied on" table to `requirements.md` (D24).
1.4 Push the branch; the workflow runs and is green on the existing tests.
1.5 Commit: "Add CI tests, CLAUDE.md and the facts step (Phase 3.0)".

## 2. Dump all replies (roadmap 3.4)

2.1 Write tests first in `tests/test_slt.py` and `tests/test_main.py` (fake session, monkeypatch):
    - `get_vas_bundles` / `get_extra_gb`: correct path and `subscriberID` query, bearer header,
      same retry and `isSuccess` handling as `get_usage`;
    - `mask` replaces `subscriptionid` values (and keeps `name`, `limit`, `used`, `expiry_date`);
    - `--dump` and `--dump usage` print the masked usage reply; `--dump addons` and
      `--dump extragb` print the masked replies; `--dump nonsense` → argparse error, exit 2;
      `--dump addons --now` → exit 2.
2.2 Implement in `slt.py` (`get_vas_bundles`, `get_extra_gb`, `MASK_KEYS` += `subscriptionid`)
    and `main.py` (`--dump` with optional choice) (D17).
2.3 `pytest` green.
2.4 **Manual, with the user:** `python -m slt_alert.main --dump addons > tests/fixtures/addons_real.json`
    and `--dump extragb > tests/fixtures/extragb_real.json`; inspect; `pytest tests/test_fixtures.py`
    green. (Repeat `--dump addons` on/after 18 Dec for Phase 3b; not a merge requirement.)
2.5 Add the two endpoints to the MySLT API list in `specs/tech-stack.md`.
2.6 Commit: "Dump add-ons and Extra GB replies, masked (Phase 3.4)".

## 3. State load/save (roadmap 3.1)

3.1 Write tests first in `tests/test_state.py` (`tmp_path`): missing → `{}`; round trip of the
    `requirements.md` state; `indent=2`, sorted keys, no `state.json.tmp` left; corrupt (`{oops`)
    and non-object (`[]`) → `{}` plus the warning on stderr (D18).
3.2 Implement `load` and `save` in `slt_alert/state.py`.
3.3 `pytest` green.
3.4 Commit: "Add state load/save (Phase 3.1)".

## 4. Warnings and first-run baseline (roadmap 3.2)

4.1 Update `specs/message-formats.md` first (D10, D7, D9, D12, D15): general rules (Extra GB by GB
    left, rounding once, data-age suffix, Bonus hidden at 0), §2 alerts (`pct` and `gb_left`
    variants, full-story second lines, `Passed …` line), §3 → "Not in v1", §4 one line, §6 new
    set-up; examples without Night. Text must match `requirements.md` *Message examples*.
4.2 Update `config.yaml` to the new shape (D21).
4.3 Write tests first in `tests/test_parse.py`: no `Standard` line → no `main` bucket (no
    fallback) (D16); `reported_at` from `06-Dec-2026 08:06 PM` and from `2026-12-12T07:53:00`,
    aware in `Asia/Colombo`; unreadable → `None` (D15).
4.4 Write tests first in `tests/test_main.py` for `load_config` (D21): good config passes;
    `thresholds.main: [50, "x"]`, `[0]`, `[]`, `extra_gb_left: [-1]`, `summary.after: 7am`,
    `buckets: [night]` → `ConfigError`.
4.5 Write tests first in `tests/test_messages.py`:
    - `gb`: `75.0 − 73.7` → `1.3`; `1.96` → `2.0`; `1.94` → `1.9` (D9);
    - `pct_alert` and `gb_alert`: every row of the *Message examples* alert table, exactly;
      `Passed …` line only when more than one point passed; unknown cycle end; Main missing;
      age suffix ` · as of 11:00` and ` · as of 11 Dec, 23:00`;
    - `setup` on `usage_real.json` at 6 Dec → exactly the `requirements.md` example;
      nothing passed → no "Already passed" line; no buckets → `No data buckets reported by MySLT.`
4.6 Write tests first in `tests/test_rules.py` (table-driven, D5–D9, D11):
    - `level`: `pct` 49 → 0, 50 → 1, 99 (data left) → 3, used up → 4; `gb_left` 10.0 → 0,
      9.96 (→ 10.0) → 0, 9.94 → 1, 0.04 → 4 (not used up), 0 → 5;
    - baseline: `{}` → one step (set-up); levels, `cycle`, `main_used` stored; `last_summary` =
      today at 07:05, unset at 03:00; `force_summary` still only set-up;
    - rise: Main 40% → 51% → one alert; 40% → 100% → one alert listing 50, 75, 90, 100;
      same level again → nothing; Extra GB 6.3 → 4.9 → one alert (below 5); Add-ons 70% → 76% → one;
    - lower: Extra GB 1.9 → 2.8 → no message, level lowered; then 1.9 → alert again (any rise
      counts, D6); Add-ons renewal 100% → 1% → silent, then 75% alert again;
    - missing: Extra GB missing → level removed; comes back at 5.0 → alert "below 10 GB" (D6);
      Main missing → no Main alerts, Main level and `main_used` kept;
    - Bonus never alerts; buckets not in `config.buckets` ignored; alerts in bucket order;
    - steps: each step's state includes the earlier steps' changes; `run` doesn't mutate its
      input and keeps unknown keys (`last_ok`) (D19).
4.7 Implement: `slt.parse` changes; `load_config` checks; `messages` functions; `rules.level`,
    the bucket table, baseline and the warnings step of `rules.run` (returns `Result`).
4.8 `pytest` green.
4.9 Commit: "Add warnings and first-run baseline (Phase 3.2)".

## 5. Daily summary rule (roadmap 3.3)

5.1 Write tests first in `tests/test_messages.py` (`summary`): the `requirements.md` summary
    example (without the forecast line until group 7, then with it); Bonus with data shown, Bonus
    at 0 hidden; `Internet left` with and without Extra GB, left out when Main missing;
    `Main: not reported this time`; age suffix on the header (D12, D15).
5.2 Write tests first in `tests/test_rules.py`: 06:59 → no summary; 07:00 → summary; already sent
    today → none; next day 09:30 → summary; `now` in UTC (01:35Z = 07:05 SLST) acts as 07:05;
    `force_summary` at 03:00 → summary and `last_summary` = today; summary is the last step (D12).
5.3 Implement the summary content and the summary step in `rules.run`.
5.4 `pytest` green.
5.5 Commit: "Add daily summary rule with Internet left (Phase 3.3)".

## 6. New month (roadmap 3.5)

6.1 Write tests first in `tests/test_messages.py`: `new_month` with a known and an unknown end.
6.2 Write tests first in `tests/test_rules.py` (D13):
    - `31-Dec` → `31-Jan` and used 39.9 → 0.2 → 🔄 first, Main level 0, `cycle` updated;
    - date changed, used still 39.9 → no 🔄, no Main alert, `pending_cycle` stored; next check
      used 0.2 → 🔄; or 6 h after `since` with used still high → 🔄 anyway;
    - used drops without a date change → no 🔄, Main level lowered silently;
    - null expiry with a stored cycle → nothing, `cycle` kept;
    - 🔄 followed by a Main alert when the new month already crossed a point.
6.3 Implement `messages.new_month` and the new-month step in `rules.run`.
6.4 `pytest` green.
6.5 Commit: "Detect the new month safely (Phase 3.5)".

## 7. Forecast line (roadmap 3.6)

7.1 Write tests first in `tests/test_rules.py`: `cycle_start` (31 Dec → 30 Nov; 31 Mar 2027 →
    28 Feb 2027; 31 Mar 2028 → 29 Feb 2028; 15 Jan → 15 Dec of the year before); `forecast` for
    every kind; the message-formats worked example (19 Dec, 62.4 of 100 used, ends 31 Dec →
    3.3 GB/day, 30 Dec, 1 day before); the fixture on 6 Dec → 2.0 GB/day, 20 Dec, 11 days (D14).
7.2 Write tests first in `tests/test_messages.py`: `forecast_line` for all five cases plus
    `No forecast: cycle end date not reported.`; `summary` with the forecast equals the
    `requirements.md` example.
7.3 Implement `rules.Forecast`, `cycle_start`, `forecast`, `messages.forecast_line`; the summary
    step passes the forecast in.
7.4 `pytest` green.
7.5 Commit: "Add forecast line to the summary (Phase 3.6)".

## 8. Hourly run (roadmap 3.7)

8.1 Write tests first in `tests/test_main.py` (SLT and `telegram.send` monkeypatched, temp config
    and state, fixed `now`) (D20):
    - plain run, no state → sends the set-up message, `Sent 1 message(s).`, writes `state.json`;
    - second run → `Nothing to send.`, exit 0, `state.json` untouched (mtime unchanged);
    - state with lowered levels → alerts sent in order, then the summary when due;
    - `TelegramError` on the 2nd of 3 steps → exit 1; `state.json` equals step 1's state; a rerun
      sends only steps 2 and 3; the token appears nowhere in the output;
    - `--dry-run` → steps printed with `---` between them, never sends, never writes state;
    - `--now` at 03:00 on a baselined state → the summary;
    - `SltError` → exit 1 `Read failed: …`; corrupt state → warning, then baseline;
    - Phase 2 `--now` tests updated to use a baselined state; `Config OK` tests removed.
8.2 Implement `run_command` in `main.py` (replaces `now_command` and `Config OK`), with
    `state_path` and per-step saving (D19, D20).
8.3 `pytest` green.
8.4 Docs (D2, D22, D23): `mission.md` (no night; "each warning point once per crossing,
    re-armed when the bucket refills"; Bonus summary only; Main-then-Extra GB in one line);
    `architecture.md` (modules and boundaries only; state, rules and data model link to this
    phase's `requirements.md`; Telegram failure row → "save after each delivered message";
    no night); `message-formats.md` checked against the code once more.
8.5 **Manual, with the user (D25):** the checks in `validation.md` §2.
8.6 Commit: "Wire the hourly run (Phase 3.7)".

## 9. Wrap up

9.1 Run every check in `validation.md`.
9.2 Tick 3.0–3.7 in `specs/roadmap.md`.
9.3 Record any decision changed during the work in `requirements.md` (and `review.md` if it
    overturns a review decision).
9.4 Commit on `phase-3a-rules`; open the PR; CI green; ready for merge into `main`.
