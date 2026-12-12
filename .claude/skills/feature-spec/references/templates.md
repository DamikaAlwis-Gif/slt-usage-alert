# Spec templates

Skeletons distilled from `specs/2026-12-05-phase-0-foundation/`. Replace `<…>`; drop
sections that have nothing in them rather than leaving them empty.

## requirements.md

```markdown
# Phase <N>: <Title> — Requirements

Branch: `<branch>` · Roadmap items: <N.1>, <N.2>, …

## Context

<Two or three sentences: what exists now, what this phase adds, why it comes next.>

Guidance: `specs/mission.md` (<the principles that matter here>), `specs/tech-stack.md`
(<the constraints that matter here>), `specs/architecture.md` (<the parts touched>).

## Facts relied on

| Fact | Evidence |
| --- | --- |
| <what the replies contain / how SLT behaves / what the user said> | <`tests/fixtures/<file>`, or "Account holder, <spec>"> |
| **UNKNOWN:** <fact nothing shows yet> | <how and when it will be seen, e.g. `--dump addons` on 18 Dec> |

## Scope

### In

1. **<N.1> <Item title>**
   - <concrete deliverable: file, function, flag, behaviour>
2. **<N.2> <Item title>**
   - …

### Out

- <thing a reader might expect here, and which phase does it instead>

## Decisions

| # | Decision | Why |
| --- | --- | --- |
| D1 | <decision> | <reason, often a mission/tech-stack principle or the user's answer> |

## <Optional: data shapes / config keys / fixtures>

## Open questions

- <what is still unknown, and which task will settle it>
```

## plan.md

```markdown
# Phase <N>: <Title> — Plan

Branch: `<branch>`. See `requirements.md` for scope and decisions, `validation.md`
for the merge checklist. Each group ends with something that runs or a passing test.

## 1. <Item title> (roadmap <N.1>)

1.1 <small concrete task, naming files/functions>
1.2 Write tests first in `tests/test_<x>.py`:
    - <case>
    - <case>
1.3 Implement <…> (D2, D3).
1.4 Run `pytest` until green.

## 2. <Item title> (roadmap <N.2>)

…

## <k>. Wrap up

<k>.1 Run every check in `validation.md`.
<k>.2 Tick <N.1>, <N.2>, … in `specs/roadmap.md`.
<k>.3 Record any decision changed during the work in `requirements.md`.
<k>.4 Commit on `<branch>`; ready for merge into `main`.
```

## validation.md

```markdown
# Phase <N>: <Title> — Validation

The branch `<branch>` can merge into `main` only when every box below is ticked.

## 1. Tests pass

- [ ] `pytest` is green and includes the tests from plan <x.y>: <list the cases>.
- [ ] Tests make no network calls.

## 2. Manual run checks

- [ ] <exact action>: <expected result>.
      ```
      $ <command>
      <expected output>
      ```

## 3. No secrets tracked

- [ ] <e.g. fixtures are masked; `git log -p` shows no real credentials>

## 4. Housekeeping

- [ ] Layout matches `specs/architecture.md`.
- [ ] Roadmap items <N.1>, … ticked in `specs/roadmap.md`.
- [ ] Any decision changed during the work is recorded in `requirements.md`.
```
