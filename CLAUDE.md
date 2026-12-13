# SLT usage alert: house rules

Specs live in `specs/` (`mission.md`, `architecture.md`, `tech-stack.md`, `message-formats.md`,
`roadmap.md`, one folder per phase). Read the current phase's folder before changing code.

## Working
- Tests first in every task group; one commit per task group.
- Run `.venv/bin/pytest` before committing; tests never touch the network.
- Explain a decision simply first, then with a timeline of real numbers, before asking.

## Code boundaries
- Only `rules.py` decides; only `messages.py` writes message text; I/O only in `slt.py`,
  `telegram.py`, `state.py` and `main.py`.
- A message text change starts in `specs/message-formats.md`.
- No new dependencies beyond `requirements*.txt` without asking.

## Secrets
- Secrets live only in `.env` (local, git-ignored) and GitHub Secrets; never in the repo,
  commits, test fixtures or printed output.
- One exception: the hourly timer's GitHub token (fine-grained, this repo only, Actions: Read and
  write) lives only in cron-job.org.
- Fixtures from real SLT replies are captured with `python -m slt_alert.main --dump …`
  (masked) and checked by `tests/test_fixtures.py`. Never ask for raw browser requests.

## Docs
- Each fact has one home: mission = what and why; architecture = modules and boundaries;
  message-formats = message text; phase specs = detailed decisions.
- A removed concept (e.g. `night`) must not linger in `specs/` or `config.yaml`.
