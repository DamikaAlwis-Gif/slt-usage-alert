# Phase 5: Polish — Validation

The branch `phase-5-polish` can merge into `main` when sections 1–5 are ticked. Section 6 is
done on `main` with the Phase 4 wrap-up (D8).

## 1. Tests pass

- [x] `.venv/bin/pytest` is green and includes `tests/test_readme.py` (plan 1.1): every
      `config.yaml` key, every flag and `--dump` choice, every setting name, three Mermaid
      blocks, no secret-looking value.
- [x] Tests make no network calls.
- [x] CI is green on the pull request (#7).

## 2. Fresh-clone walkthrough (D9)

- [x] Following the README's *Setup* word for word in a scratch folder works without a step
      added or changed:
      ```
      $ git clone https://github.com/DamikaAlwis-Gif/slt-usage-alert.git
      $ cd slt-usage-alert && python3.12 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
      $ cp <your .env> .env
      $ .venv/bin/pytest -q            # all passed
      $ .venv/bin/python -m slt_alert.main --dump | head -3
      $ .venv/bin/python -m slt_alert.main --dry-run --now
      ✅ SLT usage alerts running
      ```
      Done 12 Dec (cloned the branch locally; `git ls-remote` reached the GitHub URL): the
      Step 1 `venv` line failed on Ubuntu without `python3.12-venv` → "Stuck?" hint added, then
      worked via `uv venv --seed`; 407 passed; `--dump` printed the masked reply;
      `--dry-run --now` printed the set-up message → Step 4 corrected.
- [x] The scratch folder is deleted afterwards (it holds a copy of `.env`).

## 3. Commands and diagrams on the real repo (D9)

- [x] Each `gh` command in *Operating* ran once and did what the README says: `gh run list`,
      `gh run view --log`, `gh cache list`, `gh workflow run check.yml -f dry_run=true` (green,
      no new `slt-state-*` key), `gh workflow disable check.yml` then `enable` (right after an
      hourly run; the next hourly run still happens).
      Done 12 Dec 15:43 SLST: dry run green, restored `slt-state-20261212-5-1`, `Nothing to
      send.`, no new key; disable → `disabled_manually`, enable → `active` (no hourly run had
      happened yet, so none could be missed).
- [ ] On github.com, `README.md` on the `phase-5-polish` branch shows the three diagrams drawn
      (not as code).

## 4. Content and secrets

- [x] No real value in the README: `grep -nE "hc-ping.com/[0-9a-f]{8}-|bot[0-9]+:|94[0-9]{9}" README.md`
      prints nothing (covered by the test, checked once by hand).
- [x] The README never tells you to type a secret at Claude Code's `!` prompt (D7):
      `grep -n "! gh secret" README.md` prints nothing.
- [x] The README links to `specs/mission.md`, `specs/architecture.md` and
      `specs/message-formats.md` instead of copying message texts or module tables.
- [x] `config.yaml` comments are one line per key ending "(see README)", and
      `.venv/bin/python -m slt_alert.main --dry-run` still loads it.
- [x] Setup is a friendly step-by-step guide (D11): it starts with "What you need", every step
      is numbered with one action and ends with what you should see, and it ends with a
      "You're done" checklist.
- [ ] The account holder has read the whole README, finds it simple and easy to follow, and
      approves it.

## 5. Housekeeping

- [x] No new dependency: `git diff main -- requirements*.txt` is empty.
- [x] Roadmap 5.1 ticked in `specs/roadmap.md`.
- [x] Any decision changed during the work is recorded in `requirements.md`.

## After the Phase 4 week (on `main`)

### 6. Confirmed facts filled in (D8)

- [ ] W1–W4 written as facts: `grep -n "to be confirmed" README.md` prints nothing.
