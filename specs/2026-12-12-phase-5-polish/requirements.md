# Phase 5: Polish — Requirements

Branch: `phase-5-polish` · Roadmap item: 5.1

## Context

The app runs hourly on GitHub Actions since 12 Dec (Phase 4), but `README.md` still says "Work
in progress" and covers only the Telegram bot. Everything else needed to set it up again or
run it day to day is spread over specs, chat and memory. Phase 5 makes `README.md` the one
runbook: what it does, how it works (with diagrams), setup from zero, every setting, operating
and troubleshooting. Phase 4's go-live week is still running; facts it settles are filled in
after 19 Dec (D8).

Guidance: `CLAUDE.md` (each fact has one home; secrets never in the repo or printed; never ask
for raw browser requests), `specs/mission.md` (what and why: the README links to it rather than
copying it), `specs/tech-stack.md` (configuration names, free-minutes limit),
`specs/architecture.md` (modules and boundaries: linked, not repeated),
`specs/message-formats.md` (message text: linked, not repeated).

## Facts relied on

| # | Fact | Evidence |
| --- | --- | --- |
| C1 | Config keys and limits: `timezone` (IANA name); `thresholds.main`, `thresholds.addons` (non-empty lists of whole numbers 1–100); `thresholds.extra_gb_left` (numbers ≥ 0); `summary.after` (`"HH:MM"`, 24 h); `health.alert_after_hours` (hours, default 24); `buckets` (non-empty, only `main`, `extra_gb`, `addons`, `bonus`). A bad value stops the run with `Config error: …` and exit 1. | `config.yaml`, `main.load_config` / `_check_config` |
| C2 | Flags: `--dump [usage\|addons\|extragb]` (masked JSON, default `usage`), `--now`, `--dry-run`; `--dump` can't be combined with the others; `--dump` and `--dry-run` need only the four SLT variables | `main.py` |
| C3 | Six required settings (five secrets + `SLT_CLIENT_ID` variable) and optional `HEALTHCHECK_URL` | `tech-stack.md` *Configuration*, `.env.example` |
| O1 | `gh secret set NAME` typed at Claude Code's `!` prompt saves an **empty** value (no paste prompt); the website or a normal terminal works | Observed 12 Dec (twice; run log showed `HEALTHCHECK_URL:` empty) |
| O2 | The first automatic (`schedule`) run can come late after the workflow lands on `main`: merged 13:35 SLST, none by 15:30 | Observed 12 Dec; GitHub docs (Phase 4 G4) |
| O3 | First run → `✅ SLT usage alerts running`, cache `slt-state-20261212-2-1`; next runs restore the newest entry and save a new one (`…-3-1`); a run takes ~20 s | Observed 12 Dec, runs 2–5 |
| O4 | healthchecks.io check, Simple schedule, period 1 h, grace 1 h, receives the ping (`HEALTHCHECK_URL: ***`, no `Ping failed`) | Observed 12 Dec, run 5 |
| K1 | `SLT_CLIENT_ID` is a public value in the MySLT web portal's JavaScript, served to visitors who are not logged in; it has changed at least once before | myslt-alerts `docs/myslt-api.md` (read 12 Dec) |
| **K2** | **UNKNOWN:** the exact steps to find `SLT_CLIENT_ID` (page, file, search word); not recorded when it was first found | README gives the general route marked "confirm next time" (D6); settled the next time it is needed |
| **K3** | **UNKNOWN:** what MySLT returns for a wrong or rotated client id (never tested, by myslt-alerts either); our health alert would say `login rejected` or `unexpected response` | Seen only if it rotates |
| **K4** | **UNKNOWN:** how often it rotates | Same doc: "one change is not a rate" |
| **W1–W4** | **UNKNOWN until the Phase 4 week review (~19 Dec):** healthchecks.io alert channel (Phase 4 H4), who gets GitHub's failure email (G9), minutes used per month (G8), when the first `schedule` run came (O2) | Phase 4 validation 6; written "(to be confirmed)" until then (D8) |

## Scope

### In

1. **5.1 README** as a runbook for the account holder (D1), sections in this order (D3):
   features, how it works (three Mermaid diagrams, D4, D5), setup from zero (local, Telegram,
   MySLT values incl. `SLT_CLIENT_ID`, GitHub secrets and variable, healthchecks.io, GitHub
   email, first run), configuration reference (D2), operating, troubleshooting, costs and
   limits.
2. `config.yaml` comments cut to one line per key pointing to the README table (D2).
3. `tests/test_readme.py`: every `config.yaml` key and every CLI flag appears in the README (D9).
4. After the Phase 4 week review: the four "(to be confirmed)" spots filled in (D8).

### Out

- Message texts in the README: they live in `message-formats.md`; the README links to it.
- Module-level architecture: stays in `architecture.md`; the README diagrams are the user's view.
- Explaining Python, git or GitHub accounts from scratch (D1).
- Image files or screenshots (D4).
- A "state across runs" diagram (interview F2; the operating section explains the cache in words).
- Code changes, beyond the comment trim and the new test.

## Decisions

| # | Decision | Why |
| --- | --- | --- |
| D1 | **Audience: the account holder, as a runbook in simple language.** Complete enough to set it all up again from zero in a year. Plain words, short sentences, a friendly tone ("you"); any technical word explained in a few words the first time (e.g. "secret: a password GitHub keeps hidden"). Assumes a terminal can be opened, nothing more. | Interview Q1, changed 12 Dec by the account holder: "use simple language + easy and friendly setup guide". |
| D2 | **Config reference = a README table** (key, meaning, allowed values, default, example change), plus what a bad value does (`Config error: …`, exit 1, red run). `config.yaml` keeps one short comment per key ending "(see README)". | Interview Q2; each fact one home. |
| D3 | **Sections:** 1 What it does (features), 2 How it works, 3 Setup, 4 Configuration, 5 Operating, 6 Troubleshooting, 7 Costs and limits. Existing Telegram steps move into Setup unchanged. | Interview Q3 (all four extras) plus the follow-up on features. |
| D4 | **Diagrams are Mermaid** blocks in `README.md`, drawn by GitHub; no image files, no new tools. | Interview F1. Edited like text, visible in diffs. |
| D5 | **Three diagrams:** (a) hourly run: GitHub timer → runner → restore state → MySLT → rules → Telegram → ping → save state; (b) who tells you when it breaks: crash → GitHub email, no runs → healthchecks.io ~2 h, MySLT unreadable → health alert 24 h; (c) what sends which message: first run / new month / warnings / add-ons warning / summary at 07:00. | Interview F2. |
| D6 | **`SLT_CLIENT_ID` steps:** the general route (open the MySLT web portal logged out, browser developer tools → Network, the login request to `omniscapp.slt.lk` carries `X-IBM-Client-Id`), marked "confirm next time" (K2); update it with `gh variable set SLT_CLIENT_ID` or the website. A warning: never paste a request or its headers anywhere (they can carry a live token). | K1/K2; `CLAUDE.md` (no raw browser requests). |
| D7 | **Secrets in setup:** the website (Settings → Secrets and variables → Actions) or `gh secret set NAME` in a normal terminal; explicitly **not** Claude Code's `!` prompt (O1). No real value, id or URL in the README: placeholders only. | O1; `CLAUDE.md` secrets rule. |
| D8 | **Merge as soon as written.** W1–W4 read "(to be confirmed after the first week)"; they are filled in by the Phase 4 wrap-up commit on `main` (Phase 4 plan 6.6), not a new branch. | Interview P1. |
| D9 | **Merge checks:** fresh-clone walkthrough of the local setup; `tests/test_readme.py`; each `gh` command in Operating run once on the real repo; the account holder reads and approves. Mermaid is checked by viewing the README on the branch on github.com (no local renderer: no new dependency). | Interview V1. |
| D10 | One branch, tests first, one commit per group. | `CLAUDE.md`. |
| D11 | **Friendly setup guide.** Starts with "What you need" (a checklist: MySLT login, Telegram, GitHub account, ~30 min). Then numbered steps, one action each, each with what you should see when it worked (e.g. `✓ Set Actions secret …`, or a Telegram message) and a "stuck?" hint where things commonly go wrong. Copy-paste commands in their own blocks; no step depends on reading another section. | Account holder, 12 Dec (see D1). |

## README outline

```
# SLT usage alert
one-line what, in plain words
## What it does          features list (summary, warnings by bucket, new cycle, health, add-ons by
                         name, forecast, never spam, free/no server); link to mission.md
## How it works          5 lines + diagram (a); diagram (c); link to architecture.md, message-formats.md
## Setup (D11)           What you need (checklist) · Step 1 get the code (clone, venv, pip)
                         · Step 2 your MySLT details (.env: username, password, 94… number,
                         SLT_CLIENT_ID per D6) · Step 3 make a Telegram bot (existing steps,
                         reworded simply) · Step 4 try it on your computer (--dump, --dry-run --now)
                         · Step 5 give GitHub your secrets (D7) · Step 6 healthchecks.io (1 h / 1 h)
                         · Step 7 email on failures · Step 8 first run · "You're done" checklist
## Configuration         table per D2
## Operating             run by hand, pause/resume, logs, cache, change a setting; diagram (b)
## Troubleshooting       symptom → meaning → fix table
## Costs and limits      minutes, cache eviction, healthchecks.io plan, cron delays
```

## Troubleshooting rows (content to cover)

| Symptom | Meaning | Fix |
| --- | --- | --- |
| `⚠️ Can't read SLT usage … login rejected` | password changed, or client id rotated (K3) | update `SLT_PASSWORD`; else re-find `SLT_CLIENT_ID` (D6) |
| `… MySLT gateway error` / `timeout` for a day | MySLT down | nothing; it recovers by itself |
| healthchecks.io "down" | no successful read for ~2 h, or no runs | Actions tab: no runs → enable the workflow; red runs → open the log |
| red run, GitHub email | crash, `Config error`, Telegram failure | open the log (`gh run view --log-failed`) |
| a second `✅ SLT usage alerts running` | cache lost (evicted or deleted); harmless | nothing |
| no `schedule` runs after setup | new schedule not started yet (O2) | wait an hour or two; else `gh workflow disable`/`enable` |
| `Ping failed: InvalidURL` | `HEALTHCHECK_URL` not a full `https://` URL | set it again (D7) |
| `⚠️ Can't read add-on details` | add-ons list failing for 24 h | nothing; Main and Extra GB alerts continue |

## Open questions

- K2: confirm the `SLT_CLIENT_ID` steps the next time it is needed, then drop "confirm next time".
- K3, K4: only seen if it rotates.
- W1–W4: filled in after the Phase 4 week review (D8).

## Changes during the work

- **Walkthrough findings (12 Dec, plan 3.1):** on Ubuntu `python3.12 -m venv` fails without the
  `python3.12-venv` package (the existing `.venv` was made with `uv`), so Step 1 got a "Stuck?"
  hint with both fixes. A fresh copy has no `state.json`, so `--dry-run --now` prints the
  `✅ SLT usage alerts running` message, not the summary; Step 4 now says so.
- **Operating (plan 3.2):** plain `gh workflow list` hides a paused workflow; the README shows
  `gh workflow list --all`.
- **Commit order:** the group 1 commit holds the README test while it still fails (it passes
  from the group 2 commit on); the branch was pushed only after group 2, so CI never ran it red.
