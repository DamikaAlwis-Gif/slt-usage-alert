# Phase 0: Foundation — Plan

Branch: `phase-0-foundation`. See `requirements.md` for scope and decisions, `validation.md`
for the merge checklist. Each group ends with something that runs or a passing test.

## 1. Project skeleton (roadmap 0.1)

1.1 Create `slt_alert/__init__.py` and empty stubs `slt.py`, `rules.py`, `telegram.py`,
    `state.py`, `main.py`, each with a one-line module docstring stating its responsibility
    (from architecture.md).
1.2 Create `requirements.txt` with pinned `requests==…` and `PyYAML==…` (current stable versions).
1.3 Create `requirements-dev.txt`: `-r requirements.txt` and pinned `pytest==…`.
1.4 Create `.gitignore`: `.env`, `state.json`, `__pycache__/`, `.pytest_cache/`, `.venv/`.
1.5 Create `config.yaml` with the full v1 defaults from requirements.md, with a comment per key.
1.6 Create `tests/__init__.py` (empty) so `pytest` discovers the folder.
1.7 Create a venv, `pip install -r requirements-dev.txt`, and confirm `python -c "import slt_alert"`
    and `pytest` (0 tests) both run.

## 2. Local env loading (roadmap 0.2)

2.1 Create `.env.example` with all six variables (D6), placeholder values and a comment each;
    mark `SLT_CLIENT_ID` as a repo variable, not a secret, in Actions.
2.2 Write tests first in `tests/test_env.py`:
    - parses `KEY=VALUE`, skips blank lines and `#` comments, strips matching quotes;
    - missing `.env` file → empty dict, no error;
    - real environment overrides `.env` value;
    - `require()` returns every missing/empty name, in a stable order;
    - running `main()` with variables missing exits with code 1 and lists all names on stderr,
      and never prints a value.
2.3 Implement `load_env(path)` and `require(names, env)` in `main.py` (D2–D5, D11).
2.4 Implement `main()`: load `.env`, merge with `os.environ` (environ wins), check required
    vars, print `Config OK` and exit 0 when all are set (placeholder for later phases).
2.5 Add `if __name__ == "__main__": main()` so `python -m slt_alert.main` works (D10).
2.6 Run `pytest` until green.

## 3. Message formats spec (roadmap 0.3)

3.1 Create `specs/message-formats.md` with a short intro: plain text vs Telegram formatting
    choice, units (GB, 1 decimal), % (whole number), dates/times in SLST, emoji set.
3.2 Write one section per message: morning summary (with forecast line), threshold alert,
    night data available, cycle reset, health alert, first-run "set up".
3.3 For each section: exact example text, a field table (field → source: `Bucket` / state /
    config → rounding/units), and variants for a missing bucket and a bucket at 0 GB.
3.4 Cover the forecast line's three cases: lasts to reset, runs out before reset (with date),
    not enough data yet (day 0 of cycle).
3.5 Record any config key changes that the formats imply back in requirements.md.
3.6 Ask for review and sign-off on message-formats.md.

## 4. Wrap up

4.1 Run every check in `validation.md`.
4.2 Tick 0.1, 0.2, 0.3 in `specs/roadmap.md`.
4.3 Commit on `phase-0-foundation`; ready for merge into `main`.
