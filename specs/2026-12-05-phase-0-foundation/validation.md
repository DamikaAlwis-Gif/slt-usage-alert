# Phase 0: Foundation — Validation

The branch `phase-0-foundation` can merge into `main` only when every box below is ticked.

## 1. Tests pass

- [x] Fresh venv: `pip install -r requirements-dev.txt` succeeds with only `requests`, `PyYAML`
      (and their own deps) at runtime and `pytest` for dev.
- [x] `pytest` is green and includes the env tests from plan 2.2:
      parsing, missing file, environment override, all-missing reporting, exit code 1, no values printed.
- [x] Tests make no network calls.

## 2. Manual run checks

- [x] With no `.env` and no variables set:
      `python -m slt_alert.main` exits with code 1 and prints one line naming all six variables.
      ```
      $ python -m slt_alert.main; echo $?
      Missing required environment variables: SLT_USERNAME, SLT_PASSWORD, ...
      1
      ```
- [x] With `.env` copied from `.env.example` and filled in: prints `Config OK`, exit code 0.
- [x] With `.env` filled in but `TELEGRAM_CHAT_ID=` empty: exit 1, names only `TELEGRAM_CHAT_ID`.
- [x] Setting a variable in the shell overrides its `.env` value.
- [x] No secret value appears in any output.
- [x] `python -c "import yaml; print(yaml.safe_load(open('config.yaml')))"` loads the full
      v1 defaults listed in requirements.md.

## 3. No secrets tracked

- [x] `git check-ignore .env state.json` prints both paths.
- [x] `git status` with a real `.env` and a dummy `state.json` present shows neither.
- [x] `git log -p` on the branch contains no real credentials (only `.env.example` placeholders).

## 4. Message formats reviewed

- [x] `specs/message-formats.md` exists and covers all six messages: morning summary (with
      forecast line), threshold alert, night data available, cycle reset, health alert, first-run "set up".
- [x] Each message has: an exact example, a field table with source (`Bucket` / state / config),
      rounding and units, emoji, and the missing-bucket and 0 GB variants.
- [x] Forecast line covers: lasts to reset, runs out before reset, too early to tell.
- [ ] The account holder has read it and signed off (noted in the PR / commit message).

## 5. Housekeeping

- [x] Layout matches `specs/architecture.md` (`slt_alert/` modules, `tests/`, `config.yaml`,
      `requirements.txt`).
- [x] Roadmap items 0.1, 0.2, 0.3 ticked in `specs/roadmap.md`.
- [x] Any decision changed during the work is recorded in `requirements.md`.
