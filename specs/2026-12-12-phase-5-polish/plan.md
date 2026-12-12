# Phase 5: Polish — Plan

Branch: `phase-5-polish`. See `requirements.md` for scope and decisions, `validation.md` for
the checklist. Tests first; one commit per group (D10); `.venv/bin/pytest` green before each
commit.

## 1. README-in-step test

1.1 Write `tests/test_readme.py` first (D9):
    - every key path in `config.yaml` (`timezone`, `thresholds.main`, `thresholds.addons`,
      `thresholds.extra_gb_left`, `summary.after`, `health.alert_after_hours`, `buckets`)
      appears in `README.md` as `` `key` ``, found by walking the loaded YAML, not a fixed list;
    - every option of the `argparse` parser (`--dump`, `--now`, `--dry-run`) and every
      `--dump` choice (`usage`, `addons`, `extragb`) appears in `README.md`;
    - every name in `main.REQUIRED_VARS` and `HEALTHCHECK_URL` appears;
    - the README has three ```` ```mermaid ```` blocks (D4, D5);
    - no secret-looking value: no `hc-ping.com/` followed by a real UUID, no `bot\d+:` token.
1.2 Run it: it fails against today's README (expected).
1.3 To read the parser's options, expose it from `main.py` as `build_parser()` (used by `main()`);
    no behaviour change.
1.4 Commit: "Test that the README covers every setting and flag (Phase 5.1)".

## 2. Write the README (roadmap 5.1)

2.1 `README.md` per the *README outline* in `requirements.md` (D1, D3, D11), in simple words:
    short sentences, "you", each technical word explained once; setup as numbered steps with
    "you should see …" after each:
    - **What it does:** features list, link to `specs/mission.md`;
    - **How it works:** diagrams (a) hourly run and (c) what sends which message (D5), links to
      `specs/architecture.md` and `specs/message-formats.md`;
    - **Setup:** local (`git clone`, `python3.12 -m venv .venv`, `.venv/bin/pip install -r
      requirements-dev.txt`, `cp .env.example .env`); MySLT values incl. `SLT_CLIENT_ID` (D6);
      Telegram (existing steps); try it (`--dump`, `--dry-run --now`); GitHub secrets and
      variable (D7); healthchecks.io (period 1 h, grace 1 h); GitHub email; first run;
    - **Configuration:** the table (D2);
    - **Operating:** run by hand, pause/resume, read logs, see the cache, change a setting;
      diagram (b) who tells you when it breaks;
    - **Troubleshooting:** the rows in `requirements.md`;
    - **Costs and limits:** ~720 of ~2,000 free minutes, cache eviction after 7 days unused,
      healthchecks.io free plan, cron delays;
    - W1–W4 written "(to be confirmed after the first week)" (D8).
2.2 `config.yaml`: one comment per key ending "(see README)" (D2).
2.3 `pytest` green (the group 1 test passes).
2.4 Commit: "Write the README: features, diagrams, setup, config, operating (Phase 5.1)".

## 3. Check it against reality (D9)

3.1 Fresh-clone walkthrough in the scratch folder, following the README word for word:
    clone, venv, install, copy `.env`, `pytest`, `--dump`, `--dry-run --now`. Fix any step that
    doesn't work as written.
3.2 Run each `gh` command in *Operating* once on the real repo: `gh run list`, `gh run view
    --log`, `gh cache list`, `gh workflow run check.yml -f dry_run=true` (no state change), and
    `gh workflow disable` / `enable` right after an hourly run.
3.3 Push the branch; view `README.md` on github.com on the branch: the three diagrams draw.
3.4 Commit any fixes: "Fix README steps found in the walkthrough (Phase 5.1)" (skip if none).

## 4. Wrap up

4.1 Run every check in `validation.md`; the account holder reads the README and approves.
4.2 Tick 5.1 in `specs/roadmap.md`, noting the W1–W4 follow-up in the Phase 4 wrap-up (D8).
4.3 Record any decision changed during the work in `requirements.md`.
4.4 Commit; open the PR; CI green; merge.

## 5. After the Phase 4 week (on `main`, with Phase 4 plan 6.6)

5.1 Replace the four "(to be confirmed …)" spots with the W1–W4 answers; `grep -n "to be
    confirmed" README.md` prints nothing. Part of the Phase 4 wrap-up commit (D8).
