# Phase 3b: Add-ons by name — Plan

Branch: `phase-3b-add-ons-by-name`. See `requirements.md` for scope and decisions,
`validation.md` for the merge checklist. Tests first in every group; one commit per group
(D14); `.venv/bin/pytest` green before each commit. Groups 1–4 can be done before 18 Dec;
group 5 needs the renewal (D12).

## 1. Message formats and docs (no code)

1.1 `specs/message-formats.md` (D11):
    - §1 summary example: the add-on line by name with `· renews in 6 days (25 Dec)`; the
      suffix rules (`in N days`, `tomorrow`, `today`, none); the fallback line
      `… · details not available`;
    - §2 "Add-ons, one total" → "Add-ons, by name" with the two alert texts and the suffix;
    - new §7 "Can't read add-on details" (D10) with its fields and when it is sent;
    - §6 set-up: `Already passed` names the add-on;
    - "Not in v1": drop "Add-ons by name with renewal dates: Phase 3b".
1.2 `specs/architecture.md`: `addons` = add-ons by name (`addon:<name>`), total only as
    fallback; link to this spec for the add-on rules.
1.3 `specs/roadmap.md` 3.9: "warnings start again when the date changes" → "when its used
    drops (renewal)"; "Renews 18 Dec" → "renews in N days (18 Dec)" (D3, D11).
1.4 `config.yaml`: the `thresholds.addons` comment (see requirements *Config*).
1.5 Commit: "Spec add-ons by name in message formats (Phase 3b)".

## 2. Add-ons read (roadmap 3.8)

2.1 Write tests first in `tests/test_parse.py` (`parse_addons`, `with_addons`):
    - `addons_real.json` → one bucket `addon:Youth Add-on (7 days)`, label `Youth Add-on (7 days)`,
      20.0 / 3.6 GB, `renews` = 18 Dec 2026 (today 12 Dec);
    - MB values converted; null and zero-limit entries skipped; empty list → `[]`;
    - two entries named the same, renewing 21 Dec and 18 Dec → keys `addon:<name>` (18 Dec) and
      `addon:<name> #2` (21 Dec); unknown date sorts last (D2);
    - `expiry_date` `01-Jan` on 28 Dec → 1 Jan next year; `18-Dec` on 19 Dec → 18 Dec next year;
      unreadable → `renews=None` (D5);
    - no `dataBundle` or non-numeric `used` → `SltError`;
    - `with_addons(usage, addons)` replaces the `addons` total with the named buckets, in its place.
2.2 Implement `Bucket.renews`, `Usage.addons_failed`, `slt.parse_addons`, `slt.with_addons`
    (D1, D2, D5). `--dump` unchanged. `main.py` does not read the list yet: that comes with the
    rules that use it (groups 3 and 4), so every commit keeps a working summary.
2.3 `pytest` green.
2.4 Commit: "Parse add-ons by name (Phase 3.8)".

## 3. Per-add-on warnings and texts (roadmap 3.9)

3.1 Write tests first, table-driven, in `tests/test_rules.py` and `tests/test_messages.py`:
    - add-on 70% → 76% → one alert `🟠 Youth Add-on (7 days) passed 75% used · renews in 3 days (18 Dec)`;
      76% → 100% → `⛔ … used up · renews tomorrow (18 Dec)`; same level → nothing (D7);
    - renewal: 100% (date 18 Dec) → 0% (date 25 Dec) → silent, level 0; then 76% → alert again (D3);
    - date changes but used stays 100% → nothing (D3);
    - add-on missing from a successful list → level removed; back at 80% → alert (D4);
    - two same-name add-ons → two lines, independent levels (D2);
    - state with 3a's `levels.addons: 1` and add-on at 80% → `addons` key dropped,
      `🟠 … passed 75% used` sent (D9);
    - baseline with the list: levels per `addon:*`, `Already passed … Youth Add-on (7 days) 75%`;
    - no message on renewal (D8);
    - suffix: renews in 6 days / tomorrow / today / none; stale data:
      `· renews in 3 days (18 Dec) · as of 11:00` (D11).
3.2 `tests/test_main.py`: the fake MySLT also returns an add-ons reply; a plain run reads it
    after the usage reply and the summary shows the named line (D1).
3.3 Implement the second read in `main.read_usage` (success path), and in `rules.py` (the `addons` entry in `buckets` expands to the `addon:*` buckets;
    `points_for` maps `addon:*` to `thresholds.addons`) and `messages.py` (`renews_suffix`,
    add-on alert and line texts) (D3, D4, D7–D9, D11).
3.4 `pytest` green; `--dry-run` from a hand-edited state shows a named add-on alert.
3.5 Commit: "Warn per add-on by name (Phase 3.9)".

## 4. Add-ons read failure

4.1 Write tests first in `tests/test_rules.py` and `tests/test_messages.py`:
    - `addons_failed=True`, stored `addon:Youth…: 1` → no add-on alert, level kept, summary shows
      `🟡 Add-ons: 6.6 of 20 GB left (67% used) · details not available` (D6);
    - list back at 80% after a failed hour where it crossed 75% → one alert then, never two (D6);
    - first failure Mon 10:05 → `addons_failure.since` set, no message; Tue 09:05 → none;
      Tue 10:05 → `⚠️ Can't read add-on details` / `Failing since Mon 21 Dec, 10:05.` …, `warned`
      set; Tue 11:05 → none; Wed 10:05 → again (D10);
    - success after failures → `addons_failure` removed, no message (D10);
    - warning order: after alerts, before the summary; Main alerts unaffected by the failure.
    - `read_usage`: `get_vas_bundles` raises (gateway) → usage keeps the `addons` total,
      `addons_failed=True`, stderr `Add-ons read failed: …` with no secret; the run continues;
      a login failure still prints `Read failed: …` and exits 1 (D6).
4.2 Implement the failure path in `main.read_usage`, and in `rules.py` and `messages.py`
    (`addons_failing`) (D6, D10).
4.3 `pytest` green.
4.4 Commit: "Keep going when the add-ons read fails (Phase 3b)".

## 5. Renewal on real data (needs 18–19 Dec)

5.1 **Today, with the user:** `--dump usage` and `--dump addons` back to back; compare
    `vas_data_summary` with `package_summary` (F5). Save as
    `tests/fixtures/usage_same_time.json` / `addons_same_time.json` only if they show something new.
5.2 **Fri 18 Dec ~21:00 and ~22:30, Sat 19 Dec morning, with the user:**
    `python -m slt_alert.main --dump addons > tests/fixtures/addons_<before_renewal|after_renewal|next_morning>.json`;
    inspect (F1–F4); `pytest tests/test_fixtures.py` green.
5.3 Write a test replaying before → after (→ next morning) through `parse_addons` and
    `rules.run`: no renewal message, the level drops to 0, the suffix moves to `(25 Dec)`.
5.4 If a fixture contradicts a decision (e.g. `used` does not reset, the name changes), stop and
    agree the change with the user; record it under "Changes during the work" in `requirements.md`.
5.5 Fill in F1–F5 in `requirements.md` *Facts relied on* from what was seen.
5.6 Commit: "Check add-ons against the real renewal (Phase 3b)".

## 6. Wrap up

6.1 Run every check in `validation.md`.
6.2 Tick 3.8 and 3.9 in `specs/roadmap.md`.
6.3 Record any decision changed during the work in `requirements.md`.
6.4 Commit on `phase-3b-add-ons-by-name`; open the PR; merge before Phase 4 starts (D12).
