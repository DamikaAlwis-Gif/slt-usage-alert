# Phase 4: Automate — Plan

Branch: `phase-4-automate`. See `requirements.md` for scope and decisions, `validation.md` for
the checklist. Tests first in every group; one commit per group (D15); `.venv/bin/pytest` green
before each commit. Groups 1–5 happen on the branch and end in the merge; group 6 happens on
`main` after merge (D13).

## 1. Specs and docs (no code)

1.1 `specs/message-formats.md` (D12):
    - §5: "Sent by `main.py`" → decided by `rules.py` when a read fails (D2); the category list
      from D4; the timing as in D2 (first failure, then at most once per 24 h);
    - new section "Run report (not sent)": the two line shapes from D11, where it goes
      (`$GITHUB_STEP_SUMMARY`), and that it is never sent to Telegram.
1.2 `specs/architecture.md`: failure table (gateway / login rejected → exit 0, `Read failed: …`,
    no ping, health alert after 24 h; Telegram failure → exit 1 and GitHub email); `main.py` also
    pings healthchecks.io and writes the run report; `check.yml` described as built; health and
    `last_ok` in `rules.py`.
1.3 `specs/tech-stack.md`: `HEALTHCHECK_URL` (secret, optional) in *Configuration*;
    healthchecks.io ping, `/log` under *External interfaces*.
1.4 `specs/roadmap.md`: 4.3 → "**Health alert and dead-man's ping:** 24 h without a successful
    read → one alert per 24 h; healthchecks.io ping after each good read; run report line";
    remove the "Monitoring the live runs" line under *Later*.
1.5 `backlog/2026-12-12-monitoring-live-runs.md`: first line "Decided in
    `specs/2026-12-12-phase-4-automate/requirements.md` D1" (keep the discussion).
1.6 `.env.example`: commented-out `# HEALTHCHECK_URL=https://hc-ping.com/<uuid>` with one line
    saying it's optional.
1.7 Commit: "Spec the hourly run, health alert and ping (Phase 4)".

## 2. Health alert (roadmap 4.3)

2.1 Write tests first:
    - `tests/test_slt.py`: rejected login → `kind == "login"`; gateway 500 ×3 → `"gateway"`;
      timeout ×3 → `"timeout"`; connection error ×3 → `"gateway"`; not JSON / `isSuccess` false /
      no `dataBundle` → `"unexpected"` (D4);
    - `tests/test_rules.py`, table-driven, with the requirements timeline:
      Mon 09:05 good read → `last_ok` 09:05, no `read_failure`;
      Mon 10:05 `read_failed(kind="login")` → `read_failure.since` 10:05, no message;
      Tue 09:04 → nothing; Tue 09:05 → health alert, `warned` set;
      Tue 10:05 → nothing; Wed 09:05 → alert again;
      good read after failures → `read_failure` gone, `last_ok` updated, no recovery message (D2, D3);
      `alert_after_hours: 6` → alert at Mon 15:05;
    - first read fails on empty state → state `{"read_failure": …}`; 24 h later alert says
      `No successful read since setup.`; next good read → set-up message, no alerts (D5);
    - `read_failed` never touches `levels`, `cycle`, `last_summary`;
    - `tests/test_messages.py`: §5 text for 26 h (`last: Thu 3 Dec, 05:05`), for "since setup",
      and each of the four reasons (D4).
2.2 `tests/test_main.py`: login rejected → stderr `Read failed: Login rejected (HTTP 401)`,
    exit 0, state saved with `read_failure`; same with health due → alert sent, exit 0;
    `--dry-run` with failed read → prints `Nothing to send.`, no state written (D6).
2.3 Implement `SltError.kind` (`slt.py`), `rules.read_failed`, `last_ok` in `rules.run` and the
    baseline, first-run check on `levels` (`rules.py`), `messages.failure_reason`,
    `messages.health`, and the failed-read path in `main.run_command` (D2–D6).
2.4 `pytest` green.
2.5 Commit: "Send the health alert when MySLT can't be read for 24 h (Phase 4.3)".

## 3. Ping, `/log` and run report (roadmap 4.3)

3.1 Write tests first in `tests/test_main.py` (fake session records requests; no network):
    - good plain run with `HEALTHCHECK_URL` → one `GET <url>` after the MySLT read, before
      Telegram (D7);
    - failed read → `POST <url>/log` with body `Read failed: login rejected` (D8);
    - no `HEALTHCHECK_URL` → no ping; `--dry-run` and `--dump` → no ping (D7);
    - ping raises `ConnectionError` → stderr `Ping failed: ConnectionError`, exit code unchanged,
      the URL not in any output (D7);
    - `GITHUB_STEP_SUMMARY` set to a temp file → one line appended:
      `Main 62% used · Extra GB 8.4 GB left · Youth Add-on (7 days) 18% used · sent 0 messages`;
      failed read → `Read failed: login rejected · sent 0 messages`; unset → no file written (D11);
    - `tests/test_messages.py`: `run_report` for both shapes; `sent 1 message` singular.
3.2 Implement `main.ping`, the report write and `messages.run_report` (D7, D8, D11).
3.3 `pytest` green; a local `--dry-run` still shows the same messages as before.
3.4 Commit: "Ping healthchecks.io and write a run report (Phase 4.3)".

## 4. Workflow and state in cache (roadmap 4.1, 4.2)

4.1 Write tests first in `tests/test_workflow.py` (loads `.github/workflows/check.yml` with PyYAML;
    note YAML reads the `on:` key as `True`):
    - schedule cron `35 * * * *`; `workflow_dispatch` inputs `now` and `dry_run`, boolean (D10);
    - `concurrency.group == "slt-check"`, `cancel-in-progress` false; `timeout-minutes: 5`;
      `permissions: {contents: read}` (D10);
    - the env names are exactly `main.REQUIRED_VARS` + `HEALTHCHECK_URL`; `SLT_CLIENT_ID` comes
      from `vars.`, the rest from `secrets.` (D10);
    - a `actions/cache/restore@v4` step with `restore-keys: slt-state-` before the run step; a
      `actions/cache/save@v4` step after it, with `if:` containing `always()` and the "changed"
      output, and a key containing `run_number` and `run_attempt` (D9).
4.2 Write `.github/workflows/check.yml` (D9, D10): checkout, setup-python 3.12 (pip cache),
    install, restore, hash before, run `python -m slt_alert.main` plus `--now` / `--dry-run` from
    the inputs, hash after (`changed=true|false` output), save when changed.
4.3 `pytest` green; `tests.yml` still runs on push.
4.4 Commit: "Run hourly on GitHub Actions with state in the cache (Phase 4.1, 4.2)".

## 5. Before merge

5.1 Run validation sections 1–5.
5.2 Record any decision changed during the work in `requirements.md`.
5.3 Commit; push; open the PR; CI green; merge into `main` (D13).

## 6. Go live on `main` (roadmap 4.4, after merge)

6.1 healthchecks.io: create a free account and one check "slt-usage-alert", period 1 h, grace
    1 h (D14); add Telegram as a channel if offered (H4), otherwise keep email.
6.2 GitHub: Settings → Notifications → Actions → "Only notify for failed workflows".
6.3 Add secrets (`gh secret set <NAME>` with the value typed at the prompt, never on the command
    line): `SLT_USERNAME`, `SLT_PASSWORD`, `SLT_SUBSCRIBER_ID`, `TELEGRAM_BOT_TOKEN`,
    `TELEGRAM_CHAT_ID`, `HEALTHCHECK_URL`; variable `gh variable set SLT_CLIENT_ID`.
6.4 First run: `gh workflow run check.yml` → Telegram `✅ SLT usage alerts running`,
    healthchecks shows a ping, a `slt-state-*` cache exists. Note the run's duration (S3).
6.5 Dead-man test, crash-email test, week review: validation 6 (D14).
6.6 Record G8, G9, H4, S3 answers under "Changes during the work" in `requirements.md`; tick
    4.1–4.4 in `specs/roadmap.md` and validation 6; one commit on `main`:
    "Go live: tick Phase 4 after the watched week".
