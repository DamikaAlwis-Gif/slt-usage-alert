# Phase 0: Foundation — Requirements

Branch: `phase-0-foundation` · Roadmap items: 0.1, 0.2, 0.3

## Context

Nothing exists yet besides the specs. Phase 0 lays down the empty project so every later
phase (SLT read, Telegram, rules, Actions) has a place to land, a way to load secrets locally,
and an agreed design for every message the bot will send.

Guidance: `specs/mission.md` (principles: simple over clever, configuration over code,
secrets never in the repo), `specs/tech-stack.md` (Python 3.12, `requests` + `PyYAML` only,
`pytest` dev only), `specs/architecture.md` (layout, data model, state, rules).

## Scope

### In

1. **0.1 Project skeleton**
   - `slt_alert/` package with `__init__.py` and empty module stubs matching the architecture
     layout: `slt.py`, `rules.py`, `telegram.py`, `state.py`, `main.py`.
   - `requirements.txt` (runtime, pinned) and `requirements-dev.txt` (`-r requirements.txt` + pinned `pytest`).
   - `.gitignore`: `.env`, `state.json`, `__pycache__/`, `.pytest_cache/`, `.venv/`.
   - `config.yaml` with **all v1 defaults** (see below).
   - `tests/` with at least the env-loading tests from 0.2.
2. **0.2 Local env loading**
   - `.env.example` listing every variable from tech-stack.md with placeholder values and comments.
   - `main.py` loads `.env` (if present) using a small stdlib parser, then reads env vars.
   - Real environment variables take precedence over `.env` values (so GitHub Actions secrets win).
   - If any required variable is missing or empty, `main.py` prints **all** missing names in one
     message and exits non-zero.
3. **0.3 Message formats spec**
   - `specs/message-formats.md`: design only, no code. Covers the six messages: morning summary
     (with forecast line), threshold alert, night data available, cycle reset, health alert,
     first-run "set up".
   - For each: an exact example, every field with its source (`Bucket`, state, config),
     rounding/units, emoji, and how it reads when a bucket is missing or at 0 GB.

### Out

- Any HTTP call to MySLT or Telegram (Phase 1–2).
- Config loading/validation logic beyond what main.py needs to start (config is read in later phases).
- CLI flags `--now`, `--dry-run`, `--dump` (added with the features that use them).
- GitHub Actions workflow and CI (Phase 4–5).
- README (5.1).

## Decisions

| # | Decision | Why |
| --- | --- | --- |
| D1 | Whole Phase 0 in one branch and one spec folder. | The three items are small and only make sense together. |
| D2 | `.env` parsed with a ~15-line stdlib helper; **no `python-dotenv`**. | Tech stack allows only `requests` and `PyYAML` at runtime. |
| D3 | Parser supports `KEY=VALUE`, blank lines, `#` comments, optional surrounding quotes. Nothing else (no interpolation, no `export`). | Simple over clever. |
| D4 | Real env vars override `.env`. | Actions secrets must win; local file is a convenience only. |
| D5 | Missing vars: collect all, print `Missing required environment variables: A, B` to stderr, exit code 1. | One fix cycle instead of several; "fail loud". |
| D6 | Required vars: `SLT_USERNAME`, `SLT_PASSWORD`, `SLT_SUBSCRIBER_ID`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `SLT_CLIENT_ID`. | From tech-stack.md configuration table. |
| D7 | Never print secret values, only names. | Own-account safety; logs are visible in Actions. |
| D8 | `config.yaml` ships complete v1 defaults now. | Later phases only read it; no config churn per phase. |
| D9 | Pinned exact versions (`==`) in `requirements.txt`; `pytest` in `requirements-dev.txt`. | Reproducible runs on GitHub runners. |
| D10 | Entry point is `python -m slt_alert.main`. | Works without install or path hacks. |
| D11 | Env loading lives in `main.py` (a function such as `load_env(path) -> dict` + `require(names, env) -> list[str]` missing). | Architecture: `main.py` owns wiring and config/env. Kept as plain functions so tests need no subprocess. |
| D12 | Local venv created with `uv venv` + `uv pip install -r requirements-dev.txt` (the machine's Python has no `venv`/`pip`). Any tool that installs `requirements-dev.txt` works; nothing depends on `uv`. | Found during 1.7. |
| D13 | Messages are plain text (no Telegram `parse_mode`); % used is rounded down; status emoji bands are fixed. Details in `specs/message-formats.md`. | Found during 0.3. No `config.yaml` keys changed. |

## `config.yaml` defaults

```yaml
timezone: Asia/Colombo
thresholds:
  default: [50, 75, 90, 100]   # % used
  per_bucket: {}               # e.g. addons: [90, 100]
summary:
  after: "07:00"               # first run at or after this local time
night:
  start: "00:00"
  end: "07:00"
health:
  alert_after_hours: 24
buckets: [main, night, extra_gb, addons, bonus]
```

Key names are final for v1 unless 0.3 finds a reason to change them; any change is recorded here.

## Open questions

- Night-data field is unconfirmed until 1.3; message-formats.md must read sensibly if the night
  bucket is absent.
