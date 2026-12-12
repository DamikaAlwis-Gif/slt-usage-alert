# Phase 4: Automate — Requirements

Branch: `phase-4-automate` · Roadmap items: 4.1, 4.2, 4.3, 4.4

Discussion: [`backlog/2026-12-12-monitoring-live-runs.md`](../../backlog/2026-12-12-monitoring-live-runs.md)
(how we find out when a live run breaks). Where it differs from this file, this file wins
(interview of 12 Dec).

## Context

The app runs by hand on the account holder's machine: one plain run reads MySLT, decides with
`rules.run` and sends to Telegram, keeping `state.json` on disk. Phase 4 makes it run by itself
every hour on GitHub Actions, with `state.json` kept in the Actions cache. It also adds the
health alert (MySLT unread for 24 h) and a dead-man's ping to healthchecks.io, so a job that
stops or keeps failing reaches the account holder within about 2 h. Then it goes live for a
watched week.

Guidance: `CLAUDE.md` (only `rules.py` decides, only `messages.py` writes text, I/O only in
`slt.py`/`telegram.py`/`state.py`/`main.py`, no new dependencies), `specs/mission.md` (free, no
server; never spam; fail loud, not noisy; secrets only in GitHub Secrets), `specs/tech-stack.md`
(Actions schedule + cache, ~2,000 free minutes), `specs/architecture.md` (failure handling,
scheduling), `specs/message-formats.md` §5 (health alert, changed first, D12).

## Facts relied on

| # | Fact | Evidence |
| --- | --- | --- |
| G1 | An Actions cache key can't be overwritten; a `restore-keys` prefix match restores the **newest** entry | GitHub docs, *Caching dependencies* (read 12 Dec) |
| G2 | A cache entry unused for **7 days** is evicted; 10 GB per repo, least recently used go first | Same page |
| G3 | A cache saved by a `schedule` run on `main` can be restored by later runs on `main`; other branches can read `main`'s caches, `main` can't read theirs | Same page |
| G4 | Scheduled runs can start late, and some are **dropped** under load; shortest interval 5 min | GitHub docs, *Events that trigger workflows* |
| G5 | Scheduled workflows run only from the **default branch** (`main`) | Same page |
| G6 | The 60-day auto-disable is documented for **public** repos; this repo is private (`gh repo view`, 12 Dec) | Same page; private repos aren't mentioned |
| G7 | GitHub Free includes $12 of Actions compute a month ≈ **2,000 Linux minutes** | GitHub docs, *GitHub Actions billing* |
| H1 | healthchecks.io free plan: $0, 20 checks, 100 log entries per check | healthchecks.io/pricing (12 Dec) |
| H2 | Ping URLs: `<url>` success, `<url>/fail`, `<url>/log`; `/log` records text **without changing the status**; the first 100 kB of a ping body is kept | healthchecks.io/docs/http_api |
| H3 | A check has a period (or cron + timezone) and a grace time; it goes down when no ping arrives within period + grace | healthchecks.io/docs/configuring_checks |
| S1 | A rejected login is HTTP 401 with an empty body; `slt.login` raises `SltError("Login rejected …")` | `tests/fixtures/login_rejected.json`, `slt.py` |
| S2 | Gateway errors (HTTP 5xx or `httpCode` 5xx), timeouts and connection errors are retried 3× (2 s, 4 s) and then raise `SltUnavailable` | `slt.py`, `tech-stack.md` quirks (no fixture of the gateway reply; not needed: the category comes from the exception) |
| A1 | No repo secrets or variables are set yet | `gh secret list`, `gh variable list` (12 Dec, both empty) |
| **G8** | **UNKNOWN:** whether each job is billed as a whole minute (~720 min/month assumes it) | Settings → Billing after the go-live week (validation 6) |
| **G9** | **UNKNOWN:** who gets GitHub's email when a *scheduled* run fails (backlog: whoever last edited the cron line) | Crash-email test (validation 6) |
| **H4** | **UNKNOWN:** whether healthchecks.io can alert on Telegram on the free plan, and whether its alert shows the last `/log` text; email alerts are certain | Dead-man test (validation 6) |
| **S3** | **UNKNOWN:** how long a real run takes on Actions (~30 s estimated) | First live run's log (validation 6) |

Derived: `last_ok` (D3) changes on every successful read, so "save the cache only when
`state.json` changed" (D9) saves a new entry almost every hour. Each is under 1 KB and G2 evicts
them after 7 days, so ~170 entries at most; no clean-up step.

## Scope

### In

1. **Specs first** (D12): `message-formats.md` §5 (who decides, categories) and a new
   "Run report (not sent)" section; `architecture.md` failure table and scheduling;
   `tech-stack.md` (`HEALTHCHECK_URL`, healthchecks.io); roadmap 4.3 reworded; the backlog file
   points here.
2. **4.3 Health alert**
   - `SltError.kind` (`login`, `gateway`, `timeout`, `unexpected`) (D4).
   - `rules.run` records `last_ok` and clears `read_failure`; new `rules.read_failed(state, now,
     config, kind)` decides the health alert (D2, D3).
   - First run is detected by "no `levels`", not by an empty state (D5).
   - A failed MySLT read exits **0** (green) (D1, D6).
3. **Dead-man's ping and run report** (part of 4.3 in the roadmap)
   - `main.py` pings `HEALTHCHECK_URL` after every successful read on a plain run; posts
     `Read failed: <category>` to `<url>/log` on a failed read (D7, D8).
   - One-line run report to `$GITHUB_STEP_SUMMARY` (D11).
4. **4.1 Workflow:** `.github/workflows/check.yml`, hourly cron, `workflow_dispatch` with `now`
   and `dry_run`, secrets and the client-id variable as env (D9, D10).
5. **4.2 State in cache:** restore the newest `slt-state-*`; save under
   `slt-state-<UTC date>-<run number>-<attempt>` only when `state.json` changed, also after a
   failed step (D9).
6. **4.4 Go live** (after merge, on `main`, D13): healthchecks.io check, secrets, first run,
   dead-man test, crash-email test, week review (D14).

### Out

- A Telegram "run failed" step in the workflow (interview Q2: GitHub email covers crashes, and its
  text would live outside `messages.py`).
- A recovery message after a health alert (`message-formats.md` "Not in v1").
- Deleting old caches: eviction handles them (derived above).
- README setup and config reference: roadmap 5.1. The go-live steps are in `plan.md` group 6.
- A trial run from the branch before merge (interview P1).
- Health alerts for the add-ons list alone: Phase 3b D10 already covers it.

## Decisions

| # | Decision | Why |
| --- | --- | --- |
| D1 | **Monitoring = green + ping.** A failed MySLT read exits 0. Each successful read pings healthchecks.io; no ping for ~2 h → its alert. GitHub's "failed workflows" email covers crashes (exit 1). The in-app health alert (D2) covers a read failing for 24 h. | Interview Q1. The only option that catches a crash (~5 min), GitHub not running the job (~2 h) and MySLT unreadable (~2 h) at no cost; a single bad hour stays silent. |
| D2 | **Health alert decided in `rules.py`.** `rules.read_failed(state, now, config, kind) -> Result`: on the first failed check it sets `read_failure = {"since": now, "warned": null}`, with no message. It sends §5's alert when `now − (last_ok or since) ≥ health.alert_after_hours` and (`warned` is null or `now − warned ≥` that many hours), then sets `warned`. Same shape and timing as 3b D10's `addons_failure`. | `CLAUDE.md`: only `rules.py` decides (§5 said "sent by `main.py`"; corrected, D12). Reuses one pattern and one setting. |
| D3 | **`last_ok`.** `rules.run` (and the first-run baseline) set `last_ok = now` (ISO, local) and drop `read_failure`. No recovery message. | §5 needs the last good read; "Not in v1" rules out a recovery notice. |
| D4 | **Failure categories.** `slt.py` raises with `kind`: `login` (rejected login), `gateway` (5xx, connection error after retries), `timeout` (timeouts after retries), `unexpected` (not JSON, `isSuccess` false, bad data). `messages.py` turns a kind into §5's words (`login rejected`, `MySLT gateway error`, `timeout`, `unexpected response`). | Keeps text in `messages.py`; never the raw body or a secret. |
| D5 | **First run = no `levels` in state.** After a failed first read the saved state holds only `read_failure`; the next good read must still baseline (set-up message, no burst). | Otherwise the set-up message is skipped and every passed point alerts at once (mission principle 2). |
| D6 | **Exit codes.** 0: sent, nothing to send, or MySLT read failed (`Read failed: login rejected` on stderr, health alert sent if due). 1: missing env, config error, Telegram send failed, or any unexpected crash. `--dry-run` with a failed read prints the health text if due (or `Nothing to send.`), never saves, never pings. | D1: red means the job itself is broken, which is what GitHub's email is for. |
| D7 | **Ping.** Only on a plain run (not `--dry-run`, `--dump`), only if `HEALTHCHECK_URL` is set, right after the MySLT read succeeds (before sending): `GET <url>`, one try, 10 s timeout. A ping failure prints `Ping failed: <exception type>` on stderr and never changes the exit code. The URL is never printed. `HEALTHCHECK_URL` is optional, so local runs without it never ping. | A failed ping must not fail a good run; the URL is a secret (anyone holding it can fake pings). |
| D8 | **Error to `/log`.** On a failed MySLT read (plain run, URL set): `POST <url>/log` with body `Read failed: <category>` (same words as D4, text from `messages.py`), same one-try rule as D7. Not for the add-ons list failure. | Interview Q2. The "no ping" alert page shows why, without opening GitHub; the status stays as it is (H2). |
| D9 | **State in cache (4.2).** `actions/cache/restore@v4` with key `slt-state-${{ github.run_id }}` (never matches) and `restore-keys: slt-state-` (newest wins, G1). The app runs. A step compares `sha256sum state.json` before and after; `actions/cache/save@v4` saves under `slt-state-<UTC YYYYMMDD>-<run_number>-<run_attempt>` when it changed, with `if: always()` so a state saved before a Telegram failure is kept. `run_attempt` is in the key so a re-run doesn't collide (G1). | Roadmap 4.2; D20 of Phase 3a saves after each delivered message, which only helps if the cache saves too. |
| D10 | **Workflow (4.1).** `check.yml`: `schedule: cron "35 * * * *"` (= :05 SLST) and `workflow_dispatch` with boolean inputs `now` and `dry_run`; `concurrency: {group: slt-check, cancel-in-progress: false}`; `permissions: contents: read`; `timeout-minutes: 5`; Python 3.12, `pip install -r requirements.txt`; env: the five secrets, `SLT_CLIENT_ID` from `vars`, `HEALTHCHECK_URL` from secrets. | `architecture.md` scheduling; `tech-stack.md` configuration. `dry_run` lets the go-live week check output without changing state. |
| D11 | **Run report.** When `GITHUB_STEP_SUMMARY` is set, `main.py` appends one line built by `messages.run_report`: `Main 62% used · Extra GB 8.4 GB left · Youth Add-on (7 days) 18% used · sent 0 messages`, or `Read failed: login rejected · sent 1 message` on a failed read. Not sent to Telegram. Format in `message-formats.md` (D12). | Interview Q2. For reading during the go-live week. |
| D12 | **Specs first.** `message-formats.md` §5: decided by `rules.py` (D2), categories from D4; new "Run report (not sent)" section (D11). `architecture.md`: failure table (login rejected / gateway → exit 0 + ping missing + health alert), ping in `main.py`, state in `rules.py`. `tech-stack.md`: `HEALTHCHECK_URL` secret, healthchecks.io under external interfaces. `roadmap.md` 4.3 → "Health alert and dead-man's ping"; the "Monitoring the live runs" line under Later removed. Backlog file: one line "Decided in Phase 4 requirements D1". | `CLAUDE.md`: a text change starts in `message-formats.md`; each fact one home. |
| D13 | **Merge, then go live.** Groups 1–4 and validation 1–5 before merge. After merge, on `main`: secrets, healthchecks check, first run, the week, then one commit on `main` ticks 4.4 and validation 6. | Interview P1: scheduled runs only happen from `main` (G5); a branch run would leave its cache behind (G3) and send two set-up messages. |
| D14 | **Go-live checks** (validation 6): dead-man test (disable the workflow ~3 h → healthchecks alert ~2 h after the last ping → re-enable), crash-email test (wrong `TELEGRAM_BOT_TOKEN` + `now` run → red → email; restore), week review (no gap > 2 h, minutes used, 7 summaries). healthchecks.io check: period 1 h, grace 1 h. | Interview V1. Each proves an alert reaches the account holder and settles G8, G9 or H4. Grace: a dropped run (G4) plus a 30-min-late next run is a 1.5 h gap, still under 2 h. |
| D15 | One branch, tests first in every group, one commit per group; the workflow is checked by a test that loads `check.yml` with PyYAML (no new dependency). | `CLAUDE.md`. |

## Exit and output (plain run)

| Case | stderr / stdout | Ping | Exit |
| --- | --- | --- | --- |
| Read OK, messages sent | `Sent 2 message(s).` | `GET <url>` | 0 |
| Read OK, nothing due | `Nothing to send.` | `GET <url>` | 0 |
| Read failed, health not due | `Read failed: Login rejected (HTTP 401)` · `Nothing to send.` | `POST <url>/log` | 0 |
| Read failed, health due | `Read failed: …` · `Sent 1 message(s).` | `POST <url>/log` | 0 |
| Telegram send failed | `Telegram send failed: …` | as above | 1 |
| Missing env / config error | as today | none | 1 |

## Config and secrets

No new `config.yaml` keys; `health.alert_after_hours: 24` is now used by D2 as well as 3b D10.

| Name | Where | New? |
| --- | --- | --- |
| `SLT_USERNAME`, `SLT_PASSWORD`, `SLT_SUBSCRIBER_ID`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | Secrets | added at go-live |
| `SLT_CLIENT_ID` | Variable | added at go-live |
| `HEALTHCHECK_URL` | Secret; optional in `.env.example` (commented out) | yes |

## State (`state.json`)

```json
{
  "cycle": "31-Dec",
  "pending_cycle": null,
  "levels": { "main": 1, "extra_gb": 1, "addon:Youth Add-on (7 days)": 0 },
  "main_used": 21.4,
  "last_summary": "2026-12-14",
  "last_ok": "2026-12-14T09:05:12+05:30",
  "read_failure": { "since": "2026-12-14T10:05:08+05:30", "warned": null }
}
```

`read_failure` is absent after a good read. After a failed **first** read the state is only
`{"read_failure": …}` (D5).

## Timeline (login broken from Mon 14 Dec 10:00, fixed Tue 15 Dec 12:00)

| Check (SLST) | What happens |
| --- | --- |
| Mon 09:05 | Read OK, ping, `last_ok` 09:05 |
| Mon 10:05 | `Read failed: Login rejected (HTTP 401)`, `/log`, `read_failure.since` 10:05, exit 0 (green) |
| Mon ~11:05 | healthchecks: period 1 h passed, grace running |
| Mon ~12:05 | healthchecks alert: check down (email, or Telegram if H4 allows) |
| Tue 07:05 | No summary (no data) |
| Tue 09:05 | 24 h since `last_ok` → `⚠️ Can't read SLT usage` / `No successful read for 24 h (last: Mon 14 Dec, 09:05).` / `Last error: login rejected.` |
| Tue 10:05, 11:05 | Nothing (warned < 24 h ago) |
| Tue 12:05 | Read OK, ping (healthchecks back up), `read_failure` removed, summary sent (not yet sent today) |

## Interfaces

```python
# slt.py
class SltError(Exception): kind: str   # "login" | "gateway" | "timeout" | "unexpected"   (D4)

# rules.py
def run(state, usage, now, config, force_summary=False) -> Result   # + last_ok, - read_failure (D3)
def read_failed(state, now, config, kind) -> Result                 # health alert (D2)

# messages.py
def failure_reason(kind) -> str                                     # "login rejected" … (D4)
def health(last_ok, now, kind) -> str                               # §5 (D2)
def read_failed(kind) -> str                                        # "Read failed: login rejected" (D8)
def run_report(usage, config, sent, kind=None) -> str               # D11; usage None = read failed

# main.py
def ping(session, url, path="", body=None) -> None                  # D7, D8; never raises
def write_report(env, line) -> None                                 # D11; GITHUB_STEP_SUMMARY
```

## Open questions

- G8, G9, H4, S3: settled during the go-live week (validation 6); answers recorded here under
  "Changes during the work".
- If healthchecks.io can't alert on Telegram (H4), its email alert is used; no code change.
- G6: if GitHub ever disables the private repo's schedule, the dead-man alert (D1) is how it
  shows.

## Changes during the work

- **Interfaces:** `messages.run_report` takes `config` (for the bucket order) and the delivered
  count, `kind` last; `messages.read_failed(kind)` builds the `/log` body; `main.write_report`
  writes the line. No decision changed.
- **Tests updated, not weakened:** a second run with nothing to send now saves the new `last_ok`
  (D3), so `test_second_run_sends_nothing_and_leaves_state_alone` became
  `…_and_only_updates_last_ok`; the two "failed read exits 1" tests became exit-0 tests (D6).
- **Validation:** "GitHub parses `check.yml`" moved from before merge to the go-live setup:
  `gh workflow list` shows only workflows on `main` or that have run (12 Dec, PR #6). Before
  merge it is covered by `tests/test_workflow.py` and a `bash -n` check of its shell steps.
