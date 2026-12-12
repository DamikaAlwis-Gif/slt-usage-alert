# Roadmap

Small, ordered pieces of work. Each piece gets its own spec in `specs/` before it is built,
and ends with something that runs or a passing test.

## Phase 0: Foundation

- [x] **0.1 Project skeleton:** `slt_alert/` package, `requirements.txt`, `.gitignore` (`.env`, `state.json`), `config.yaml` with defaults, empty `tests/`.
- [x] **0.2 Local env loading:** `.env.example`; `main.py` reads env vars and fails clearly if one is missing.
- [x] **0.3 Message formats spec:** `specs/message-formats.md` drafts how every message looks and
      what data it contains: morning summary (with forecast line), threshold alert, night data
      available, cycle reset, health alert, and the first-run "set up" message. For each: an exact
      example, every field with its source (`Bucket`, state, config), rounding/units, emoji, and
      how it reads when a bucket is missing or at 0 GB. Design only, no code. Tasks 2.2 and 3.x
      implement these formats.

## Phase 1: Read SLT data

- [x] **1.1 Login:** `slt.login()` with the client-id header and retry on gateway 500.
- [x] **1.2 Usage fetch:** `slt.get_usage()`, checking `isSuccess`.
- [x] **1.3 Raw dump:** `--dump` prints the masked JSON. Run once on the real account and save a
      masked copy as `tests/fixtures/usage_real.json`. **Confirms the night-data field.**
- [x] **1.4 Parse buckets:** response → `Bucket`s (string→float, MB→GB, nulls skipped, night mapping),
      plus cycle end date from `expiry_date`. Tests against fixtures.

## Phase 2: Notify

- [x] **2.1 Telegram sender:** `telegram.send()`; README steps for BotFather and finding the chat id.
- [x] **2.2 Summary message:** implement the summary format from 0.3; `--now` sends it; `--dry-run` only prints.
      *First end-to-end run on my machine.*

## Phase 3a: Rules (pure, tested)

Alerts from the usage reply we already read. Design: `specs/2026-12-12-phase-3a-rules/` (`discovery.md`, `review.md`).

- [x] **3.0 CI tests:** run `pytest` on push and pull request (moved up from 5.2).
- [x] **3.1 State load/save:** `state.json`; missing → empty.
- [x] **3.2 Warnings:** one shared rule; % used for Main (50/75/90/100) and Add-ons as one total
      (75/100); GB left for Extra GB (10/5/2/1/0); Bonus summary only; messages say what's next;
      one message lists every point crossed; first-run baseline.
- [x] **3.3 Daily summary rule:** once per day after 07:00 SLST; adds "Internet left" (Main + Extra GB).
- [x] **3.4 Dump all replies:** `--dump usage|addons|extragb`, masked (incl. `subscriptionid`), so
      real replies are captured without pasting browser requests.
- [x] **3.5 Cycle reset:** new month detected; warnings start again; send notice.
- [x] **3.6 Forecast line:** run-out estimate inside the summary.
- [x] **3.7 Hourly run:** plain run loads state → reads MySLT → rules → sends → saves;
      `--dry-run` prints without saving; `--now` forces the summary.

## Phase 3b: Add-ons by name

Design: `specs/2026-12-12-phase-3b-add-ons-by-name/`. Checked against the real renewal of 18 Dec before merge.

- [x] **3.8 Add-ons read:** `GetDashboardVASBundles` parser and per-add-on data (fetching is in 3.4).
- [x] **3.9 Per-add-on warnings:** each add-on tracked by name; warnings start again when its
      used drops (renewal); "renews in 6 days (18 Dec)" in alerts and summary; the run continues
      when only the add-ons list fails.

## Phase 4: Automate

Design: `specs/2026-12-12-phase-4-automate/`. Merged first, then watched live for a week on `main`.

- [ ] **4.1 Workflow:** `.github/workflows/check.yml`: hourly cron, Python setup, secrets, `workflow_dispatch`
      with `now` and `dry_run` inputs.
- [ ] **4.2 State in cache:** restore the newest `slt-state-*` cache, save `state.json` under a new key
      `slt-state-<date>-<run number>-<attempt>` only when it changed (a cache key can't be overwritten).
- [ ] **4.3 Health alert and dead-man's ping:** 24 h without a successful read → one alert per
      24 h; a failed read exits 0; healthchecks.io ping after each good read; run report line.
- [ ] **4.4 Go live:** private repo, secrets added, first run baselines; watch for one week.

## Phase 5: Polish

- [x] **5.1 README:** setup, config reference, re-extracting `SLT_CLIENT_ID` when it rotates.
      Design: `specs/2026-12-12-phase-5-polish/`. Four "to be confirmed" facts are filled in
      with the Phase 4 wrap-up after the go-live week.

## Later (not v1)

- Night data alert (3.4): needs a night bucket, which the account doesn't have (Phase 1 D16).
- Evening heads-up before the night window.
- Add-on expiry reminders (`BBVAS/GetDashboardVASBundles`).
- Interactive `/usage` command (needs an always-on host).
- Bill-due reminders.
