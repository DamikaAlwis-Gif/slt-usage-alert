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

- [ ] **2.1 Telegram sender:** `telegram.send()`; README steps for BotFather and finding the chat id.
- [ ] **2.2 Summary message:** implement the summary format from 0.3; `--now` sends it; `--dry-run` only prints.
      *First end-to-end run on my machine.*

## Phase 3: Rules (pure, tested)

- [ ] **3.1 State load/save:** `state.json`; missing → empty.
- [ ] **3.2 Thresholds:** default + per-bucket lists; fire once per cycle; highest only; first-run baseline.
- [ ] **3.3 Daily summary rule:** once per day after 07:00 SLST.
- [ ] **3.4 Night alert:** once per night inside 00:00–07:00 SLST.
- [ ] **3.5 Cycle reset:** detect via expiry change or main-used drop; clear fired; send notice.
- [ ] **3.6 Forecast line:** run-out estimate inside the summary.

## Phase 4: Automate

- [ ] **4.1 Workflow:** `.github/workflows/check.yml`: hourly cron, Python setup, secrets, `workflow_dispatch`
      with `now` input.
- [ ] **4.2 State in cache:** restore/save `state.json` via `actions/cache`, saving only when it changed.
- [ ] **4.3 Health alert:** 24 h without a successful read → one alert per 24 h.
- [ ] **4.4 Go live:** private repo, secrets added, first run baselines; watch for one week.

## Phase 5: Polish

- [ ] **5.1 README:** setup, config reference, re-extracting `SLT_CLIENT_ID` when it rotates.
- [ ] **5.2 CI tests:** run `pytest` on push.

## Later (not v1)

- Evening heads-up before the night window.
- Add-on expiry reminders (`BBVAS/GetDashboardVASBundles`).
- Interactive `/usage` command (needs an always-on host).
- Bill-due reminders.
