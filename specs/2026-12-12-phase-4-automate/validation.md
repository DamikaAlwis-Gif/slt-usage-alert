# Phase 4: Automate — Validation

The branch `phase-4-automate` can merge into `main` when sections 1–5 are ticked. Section 6 is
done on `main` after merge (D13); roadmap 4.4 is ticked only when it is complete.

## Before merge

### 1. Tests pass

- [x] `.venv/bin/pytest` is green and includes:
      - kinds (plan 2.1): `login`, `gateway` (5xx and connection error), `timeout`, `unexpected`;
      - health (plan 2.1): the Mon 09:05 → Wed 09:05 timeline (first failure silent, alert at
        24 h, not again within 24 h, again after 24 h); recovery silent and clears
        `read_failure`; `alert_after_hours: 6`; failed first read → "since setup", then a set-up
        message and no alert burst;
      - wiring (plan 2.2): failed read exits 0 with `Read failed: …`; health alert sent and state
        saved; `--dry-run` writes no state;
      - ping (plan 3.1): `GET` after a good read, before Telegram; `POST /log` with
        `Read failed: login rejected`; none without the URL, on `--dry-run` or `--dump`; a ping
        failure doesn't change the exit code and never prints the URL;
      - run report (plan 3.1): both line shapes appended to `GITHUB_STEP_SUMMARY`; nothing when unset;
      - workflow (plan 4.1): cron, inputs, concurrency, permissions, timeout, env names, restore and
        save steps with `always()` and `run_attempt` in the key.
- [x] Tests make no network calls.
- [x] CI (`tests.yml`) is green on the pull request (#6).

### 2. Manual run checks (local, before merge)

- [x] A local dry run still works and doesn't ping (no `HEALTHCHECK_URL` in `.env`):
      ```
      $ .venv/bin/python -m slt_alert.main --dry-run --now
      📊 SLT data · Sat 12 Dec
      ...
      ```
      (numbers as on the day; no `Ping failed` line). Done 12 Dec: summary printed, exit 0.
- [x] A local dry run with a wrong `SLT_PASSWORD` (set for that one command only) exits 0 and
      prints no secret:
      ```
      $ SLT_PASSWORD=wrong .venv/bin/python -m slt_alert.main --dry-run; echo "exit $?"
      Read failed: Login rejected (HTTP 401)
      Nothing to send.
      exit 0
      ```
- [x] The account holder has read §5 (health alert) and "Run report (not sent)" in
      `specs/message-formats.md` and confirms they read right (approved 12 Dec).

### 3. No secrets tracked

- [x] No new fixture files: `git diff --stat main -- tests/fixtures` prints nothing.
- [x] `git log -p --format= main..` shows no `.env` value and no `hc-ping.com/` UUID (only the
      placeholder `<uuid>` in `.env.example` and the specs, and `0000-secret-uuid` in the tests)
      (12 Dec: 0 matches for all six values).
- [x] `check.yml` takes every secret from `${{ secrets.… }}` and prints none (no `echo` of env).

### 4. Housekeeping

- [x] `specs/message-formats.md` §5 says `rules.py` decides and lists the four reasons; the run
      report section exists.
- [x] `specs/architecture.md` failure table matches *Exit and output* in `requirements.md`.
- [x] `specs/tech-stack.md` lists `HEALTHCHECK_URL` and healthchecks.io.
- [x] `specs/roadmap.md` 4.3 reworded; no "Monitoring the live runs" line under *Later*.
- [x] The backlog file points to D1.
- [x] Boundaries: `grep -n "Can't read SLT\|login rejected\|sent .* message" slt_alert/*.py`
      finds text only in `messages.py`; `grep -n "requests\.\|session\." slt_alert/rules.py slt_alert/messages.py`
      finds nothing.
- [x] No new dependency: `git diff main -- requirements*.txt` is empty.

### 5. Ready to merge

- [x] Any decision changed during the work is recorded in `requirements.md`.
- [ ] PR merged into `main`.

## After go-live (on `main`)

### 6. Live checks (D14)

- [ ] **Setup:** secrets and the `SLT_CLIENT_ID` variable added (`gh secret list` shows the six
      names, `gh variable list` shows `SLT_CLIENT_ID`); healthchecks.io check has period 1 h,
      grace 1 h.
- [ ] **GitHub parses `check.yml`:** after merge, `gh workflow list` shows `check` as active
      (moved here from section 2: GitHub lists only workflows on `main` or that have run).
- [ ] **First run:** `gh workflow run check.yml` → green; Telegram `✅ SLT usage alerts running`;
      healthchecks shows one ping; `gh cache list` shows one `slt-state-…` key. Run duration
      noted (S3).
- [ ] **Next hourly run** restores that state: green, `Nothing to send.` in the log, no second
      set-up message.
- [ ] **Run report** shows on the run page, e.g. `Main 62% used · … · sent 0 messages`.
- [ ] **Dead-man test:** after one hourly run (e.g. 10:05), `gh workflow disable check.yml`;
      a healthchecks alert arrives about 2 h after the last ping (≈ 12:05–12:20); channel noted
      (H4); `gh workflow enable check.yml`; the next run's ping clears it.
- [ ] **Crash-email test:** set `TELEGRAM_BOT_TOKEN` to a wrong value, `gh workflow run check.yml
      -f now=true` → red run; GitHub email within ~5 min; recipient noted (G9); the right token
      put back and one `-f now=true` run is green with the summary.
- [ ] **Week review** (7 days after the first run): `gh run list --workflow check.yml --limit 200`
      shows no gap longer than 2 h between scheduled runs; 7 morning summaries received;
      Settings → Billing minutes used noted (G8; ~170 expected for the week).
- [ ] G8, G9, H4, S3 recorded in `requirements.md`; roadmap 4.1–4.4 ticked; one commit on `main`.
