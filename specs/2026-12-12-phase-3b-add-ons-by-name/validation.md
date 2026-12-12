# Phase 3b: Add-ons by name — Validation

The branch `phase-3b-add-ons-by-name` can merge into `main` only when every box below is ticked.

## 1. Tests pass

- [ ] `.venv/bin/pytest` is green and includes:
      - parse (plan 2.1): `addons_real.json` → `addon:Youth Add-on (7 days)` renewing 18 Dec;
        MB, null, zero-limit, empty list; same-name `#2` ordering; year rules; bad reply → `SltError`;
      - read (plan 2.1): list OK → named buckets, no total; add-ons request fails → total kept,
        `Add-ons read failed: …` on stderr, run continues; login failure still exits 1;
      - warnings (plan 3.1): 75 and 100 per add-on; renewal re-arms silently; date change alone
        does nothing; missing add-on forgotten; two same-name add-ons independent; 3a's
        `levels.addons` dropped with one repeat alert; baseline names the add-on; suffix cases;
      - failure (plan 4.1): no add-on alerts and levels kept while failing; no double alert when
        the list returns; 24 h warning at most once per 24 h; cleared on success, no message;
      - renewal replay (plan 5.3): before → after renewal fixtures: no message, level 0, `(25 Dec)`.
- [ ] Tests make no network calls.
- [ ] CI is green on the pull request.

## 2. Real data checks

- [ ] Renewal captured: `tests/fixtures/addons_before_renewal.json` (18 Dec, before ~21:32) and
      `addons_after_renewal.json` (after) exist, masked, and `pytest tests/test_fixtures.py` is green.
- [ ] F1–F5 in `requirements.md` *Facts relied on* are filled in from the captures (no UNKNOWN
      left for F1–F5); any contradicted decision is recorded under "Changes during the work".
- [x] A real dry run shows the add-on by name (12 Dec 12:47: `🟢 Youth Add-on (7 days): 16.4 of 20 GB left (18% used) · renews in 6 days (18 Dec)`):
      ```
      $ .venv/bin/python -m slt_alert.main --dry-run --now
      ...
      🟢 Youth Add-on (7 days): 16.4 of 20 GB left (18% used) · renews in 6 days (25 Dec)
      ...
      ```
      (numbers and date as on the day; no `Add-ons:` total line).
- [x] The account holder has read the summary line, the two add-on alert texts and the
      "Can't read add-on details" text in `specs/message-formats.md` and confirms they read right
      (approved 12 Dec).

## 3. No secrets tracked

- [ ] Every new fixture shows `"subscriptionid": "***"` and no subscriber number, email or token:
      `grep -L '"subscriptionid": "\*\*\*"' tests/fixtures/addons_*.json` prints nothing.
- [ ] `git log -p main..` shows no `.env` value; `Add-ons read failed: …` never prints a secret
      (covered by the plan 2.1 test).

## 4. Housekeeping

- [ ] `specs/message-formats.md` has the add-on texts and §7, and no "Add-ons by name … Phase 3b"
      line left in "Not in v1".
- [ ] `specs/architecture.md` describes `addons` as add-ons by name with the total as fallback.
- [ ] Only `rules.py` decides, only `messages.py` writes text, I/O only in `slt.py`/`main.py`:
      `grep -n "renews\|details not available\|Can't read add-on" slt_alert/*.py` finds text only
      in `messages.py`.
- [ ] No new dependency: `git diff main -- requirements*.txt` is empty.
- [ ] Roadmap items 3.8 and 3.9 ticked in `specs/roadmap.md`, 3.9 reworded (plan 1.3).
- [ ] Any decision changed during the work is recorded in `requirements.md`.
