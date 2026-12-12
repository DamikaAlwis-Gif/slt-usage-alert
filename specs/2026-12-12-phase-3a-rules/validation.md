# Phase 3a: Rules — Validation

The branch `phase-3a-rules` can merge into `main` only when every box below is ticked.

## 1. Tests pass

- [x] `pytest` is green and includes:
      - dump (plan 2.1): new fetch functions, `subscriptionid` masked, `--dump usage|addons|extragb`,
        bad choice and `--dump … --now` rejected;
      - state (plan 3.1): missing → `{}`, round trip, sorted `indent=2`, no `.tmp` left, corrupt and
        non-object JSON → `{}` with a warning;
      - parse and config (plan 4.3, 4.4): no package-total fallback, `reported_at` in both formats,
        config validation cases;
      - messages (plan 4.5, 5.1, 6.1, 7.2): `gb` rounding, every alert row of the *Message
        examples* table, set-up and summary equal to the `requirements.md` examples, Bonus hidden
        at 0, `Internet left` variants, age suffix, `new_month`, every forecast case;
      - rules (plan 4.6, 5.2, 6.2, 7.1): levels for `pct` and `gb_left` incl. rounding edges,
        baseline, rise with the `Passed …` list, silent lowering and re-alert, missing buckets
        (Extra GB forgotten, Main kept), Bonus never alerts, summary timing incl. UTC `now` and
        `force_summary`, new month incl. waiting and the 6 h net, `cycle_start` clamping, the two
        forecast worked examples, cumulative step states, input not mutated;
      - hourly run (plan 8.1): set-up then `Nothing to send.`, state untouched when unchanged,
        failure on step 2 keeps step 1's state and the rerun sends only the rest, dry run never
        sends or saves, `--now`, `Read failed`, corrupt state;
      - all Phase 0–2 tests green (Phase 2 `--now` tests updated per plan 8.1).
- [x] Tests make no network calls: `unshare -rn .venv/bin/pytest` is green.
- [ ] CI: the `tests` workflow is green on the branch's latest push and on the PR.
- [x] `rules.py` and `messages.py` do no I/O:
      `grep -nE "open\(|requests|print\(|import os|import sys" slt_alert/rules.py slt_alert/messages.py`
      prints nothing.
- [x] One commit per task group: `git log --oneline main..` shows the 3.0, 3.4, 3.1, 3.2, 3.3,
      3.5, 3.6 and 3.7 commits.

## 2. Manual run checks (real account, D25)

- [x] **Masked dumps:** `python -m slt_alert.main --dump addons` and `--dump extragb` each print
      JSON with `"subscriptionid": "***"` (where present) and no subscriber number or email;
      saved as `tests/fixtures/addons_real.json` and `extragb_real.json`;
      `pytest tests/test_fixtures.py` is green.
- [ ] **Fresh run sends the set-up message:**
      ```
      $ rm -f state.json; python -m slt_alert.main; echo $?
      Sent 1 message(s).
      0
      ```
      The ✅ `SLT usage alerts running` message arrives with today's buckets, `Internet left: …`
      and an `Already passed (no alerts): …` line matching what is crossed. `state.json` has
      `cycle`, `levels`, `main_used`. The account holder confirms it reads right.
- [x] **Second run is quiet:** `python -m slt_alert.main; echo $?` prints `Nothing to send.` and
      `0`; nothing arrives. (Before 07:00 on a day the summary is still due, run it after 07:00:
      first `Sent 1 message(s).`, then `Nothing to send.`)
- [x] **Alerts, dry run:** `cp state.json state.json.bak`; set `"levels": {}`;
      `cp state.json edited.json`; `python -m slt_alert.main --dry-run`. Output shows one alert
      per bucket with a crossed point (e.g. `🟡 Extra GB: … GB left (below 10 GB)` with
      `Main still has … GB left.`), separated by `---`; nothing arrives; `cmp state.json edited.json`
      prints nothing. Restore: `mv state.json.bak state.json; rm edited.json`.
- [x] **New month, dry run:** `cp state.json state.json.bak`; set `"cycle": "30-Nov"` and
      `"main_used"` to a value above today's Main used (e.g. `39.0`); `--dry-run` output starts
      with `🔄 New billing cycle: ends 31 Dec (… days). Alerts start again.` Nothing is sent.
      Then set only `"cycle": "30-Nov"` (keep the real `main_used`): no 🔄 (waiting, D13).
      Restore from `state.json.bak`.
- [x] **`--now --dry-run`** on the baselined state prints the summary ending in
      `Internet left: …` and a forecast line (`⚠️ At …` or `📈 On track: …`), and sends nothing.

## 3. No secrets tracked

- [x] `git status` with `.env` and `state.json` present shows neither.
- [x] `git log -p main..` contains no bot token, chat id, SLT credentials, subscriber id or
      bearer token.
- [x] `tests/test_fixtures.py` passes, covering the new `addons_real.json` and `extragb_real.json`.

## 4. Housekeeping

- [x] `grep -rni night specs/mission.md specs/architecture.md specs/message-formats.md config.yaml`
      finds only the "Not in v1" mention in `message-formats.md` (D2, D22).
- [x] `config.yaml` matches the `requirements.md` config (no `per_bucket`, `default`, `night`).
- [x] `architecture.md` holds modules and boundaries only and links to this phase's
      `requirements.md` for state and rules (D22).
- [x] `CLAUDE.md` exists; the feature-spec skill and its template have the "Facts relied on"
      step and section (D24).
- [x] No new runtime or dev dependencies in `requirements*.txt`.
- [x] Roadmap items 3.0–3.7 ticked in `specs/roadmap.md`.
- [x] Any decision changed during the work is recorded in `requirements.md`.
