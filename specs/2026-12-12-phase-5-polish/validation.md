# Phase 5: Polish — Validation

The branch `phase-5-polish` can merge into `main` when sections 1–5 are ticked. Section 6 is
done on `main` with the Phase 4 wrap-up (D8).

## 1. Tests pass

- [ ] `.venv/bin/pytest` is green and includes `tests/test_readme.py` (plan 1.1): every
      `config.yaml` key, every flag and `--dump` choice, every setting name, three Mermaid
      blocks, no secret-looking value.
- [ ] Tests make no network calls.
- [ ] CI is green on the pull request.

## 2. Fresh-clone walkthrough (D9)

- [ ] Following the README's *Setup* word for word in a scratch folder works without a step
      added or changed:
      ```
      $ git clone https://github.com/DamikaAlwis-Gif/slt-usage-alert.git
      $ cd slt-usage-alert && python3.12 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
      $ cp <your .env> .env
      $ .venv/bin/pytest -q            # all passed
      $ .venv/bin/python -m slt_alert.main --dump | head -3
      $ .venv/bin/python -m slt_alert.main --dry-run --now
      📊 SLT data · …
      ```
- [ ] The scratch folder is deleted afterwards (it holds a copy of `.env`).

## 3. Commands and diagrams on the real repo (D9)

- [ ] Each `gh` command in *Operating* ran once and did what the README says: `gh run list`,
      `gh run view --log`, `gh cache list`, `gh workflow run check.yml -f dry_run=true` (green,
      no new `slt-state-*` key), `gh workflow disable check.yml` then `enable` (right after an
      hourly run; the next hourly run still happens).
- [ ] On github.com, `README.md` on the `phase-5-polish` branch shows the three diagrams drawn
      (not as code).

## 4. Content and secrets

- [ ] No real value in the README: `grep -nE "hc-ping.com/[0-9a-f]{8}-|bot[0-9]+:|94[0-9]{9}" README.md`
      prints nothing (covered by the test, checked once by hand).
- [ ] The README never tells you to type a secret at Claude Code's `!` prompt (D7):
      `grep -n "! gh secret" README.md` prints nothing.
- [ ] The README links to `specs/mission.md`, `specs/architecture.md` and
      `specs/message-formats.md` instead of copying message texts or module tables.
- [ ] `config.yaml` comments are one line per key ending "(see README)", and
      `.venv/bin/python -m slt_alert.main --dry-run` still loads it.
- [ ] Setup is a friendly step-by-step guide (D11): it starts with "What you need", every step
      is numbered with one action and ends with what you should see, and it ends with a
      "You're done" checklist.
- [ ] The account holder has read the whole README, finds it simple and easy to follow, and
      approves it.

## 5. Housekeeping

- [ ] No new dependency: `git diff main -- requirements*.txt` is empty.
- [ ] Roadmap 5.1 ticked in `specs/roadmap.md`.
- [ ] Any decision changed during the work is recorded in `requirements.md`.

## After the Phase 4 week (on `main`)

### 6. Confirmed facts filled in (D8)

- [ ] W1–W4 written as facts: `grep -n "to be confirmed" README.md` prints nothing.
