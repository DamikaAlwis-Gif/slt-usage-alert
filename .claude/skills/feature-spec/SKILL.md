---
name: feature-spec
description: Start the next roadmap phase of this project: find the next unfinished phase in specs/roadmap.md, create its git branch from main, interview the user (questions grouped by plan / requirements / validation), then write specs/YYYY-MM-DD-<phase-slug>/ with plan.md, requirements.md and validation.md. Use this whenever the user says "next phase", "start phase N", "spec the next feature", "feature spec", "write the spec for <roadmap item>", or wants to plan work before building it, even if they don't name the skill.
---

# Feature spec

Turns the next roadmap phase into a branch and a three-file spec, agreed with the user
before anything is written. The spec is what the implementation is built and merged against,
so its value comes from the user's decisions, not from Claude's guesses. That is why the
interview happens before any file is written.

## 1. Find the next phase

Read `specs/roadmap.md`. The next phase is the first `## Phase …` section that still has an
unticked item (`- [ ]`). If the user named a phase or item, use that instead.

If an earlier phase still has unticked items, or its spec folder's `validation.md` has
unticked boxes, mention it in one line; the user may want to finish that first.

Note the phase number, its title and every item in it (e.g. 1.1–1.4). Derive:

- **slug**: `phase-<N>-<title in kebab-case>`, e.g. `phase-1-read-slt-data`
- **branch**: the slug
- **folder**: `specs/<today YYYY-MM-DD>-<slug>/`

## 2. Make the branch

1. `git status --porcelain`: if the tree is dirty, stop and ask what to do with the changes.
2. If the previous phase's branch exists and is not merged into `main`
   (`git branch --merged main`), say so and ask whether to continue anyway.
3. `git checkout main && git pull`, then `git checkout -b <branch>`.
   If the branch already exists, ask whether to switch to it rather than recreate it.
   If there is no remote or the pull fails, say so and continue from local `main`.

## 3. Gather context

Read these before asking anything, so the questions are specific and the obvious answers
are already filled in:

- `specs/mission.md` (principles, scope), `specs/tech-stack.md` (allowed libraries, versions,
  config), `specs/architecture.md` and any other spec the phase items mention
  (e.g. `specs/message-formats.md`).
- The most recent `specs/<date>-phase-*/` folder: its decisions and open questions often
  carry into this phase, and its files show the house style to match.
- The code the phase will touch, to see what already exists.

### List the facts the phase relies on

Before asking anything, list every real-world fact the phase's rules depend on: what the
MySLT replies contain, how SLT behaves (renewals, month end, which bucket is used first), and
what the user has said about their account. For each fact, give its evidence: a fixture in
`tests/fixtures/`, or the user's own statement (with the spec it was recorded in). Mark a fact
**UNKNOWN** when nothing shows it, and suggest how to capture it (e.g.
`python -m slt_alert.main --dump addons`, masked; never ask for raw browser requests).

Show the list to the user before the interview. They may choose to capture the unknowns first
or to design with them; either way the list goes into `requirements.md` as "Facts relied on",
and each UNKNOWN that a decision depends on also goes into its open questions.

## 4. Interview the user (before writing anything)

Use the AskUserQuestion tool. Group the questions by the file they feed, and ask the
groups in this order, one AskUserQuestion call per group:

1. **Requirements**: scope in/out, decisions with real alternatives (libraries, data shapes,
   error handling, naming), anything the specs leave open.
2. **Plan**: how to split and order task groups, test-first or not, one branch vs several,
   anything about sequencing.
3. **Validation**: what must be shown before merge: which tests, which manual checks
   (e.g. a run against the real account), who signs off.

### Explain each group before asking it

Right before each AskUserQuestion call, write a short plain-text briefing in chat that
explains every question in that group. The user should understand what they are deciding
and what each choice would mean in practice before the dialog opens. For each question:

- **What it's about**: one or two simple sentences, no jargon. If a technical term can't be
  avoided, explain it in a few words.
- **Why it matters**: what changes in the project depending on the answer.
- **The options, with a concrete example each**: show what each choice would actually look
  like here: a file name, a function call, a config line, a sample message, a command and
  its output, or a short "if X happens, then Y" scenario. Use this project's real names
  and data where possible.
- **Recommendation**: which option you'd pick and why, in one line.

Example briefing for one question:

> **Q1. What should happen when the SLT login fails?**
> The script logs in to the SLT portal to read your usage. Sometimes that login fails
> (wrong password, site down). We need to decide what the script does then.
> - *Stop with a clear error* — e.g. it prints `Login failed: check SLT_PASSWORD in .env`
>   and exits. You notice right away, but no alert is sent that day.
> - *Retry a few times, then stop* — e.g. it tries 3 times, 30 seconds apart. Handles a
>   short outage, but a wrong password takes ~90 s to report.
>
> I recommend *retry, then stop*: outages are more common than password changes.

Keep each briefing short (a few lines per question) and simple; examples over abstractions.
Because the dialog may cover the chat, still make each question and option description
self-contained: restate the key point and a short example there too.

### Rules that make the interview useful

- Set each question's `header` to its group (`Requirements`, `Plan`, `Validation`) so the
  user sees which file it feeds.
- Ask only what is genuinely the user's call. If the specs already decide something, write
  it as a decision and don't ask. Put the recommended option first, labelled `(Recommended)`,
  and say why in its description.
- 1–4 questions per group. If a group has nothing worth asking, skip it and say so.
- If answers raise a new real question, ask a short follow-up round before writing.

## 5. Write the spec folder

Create `specs/<YYYY-MM-DD>-<slug>/` with the three files. Read
`references/templates.md` for the structure of each; match the style of the previous
phase's spec.

- **`requirements.md`**: context, facts relied on, scope (in/out), a numbered decisions table (D1, D2, …)
  with a *why* for each, any config/data shapes, open questions. Every answer from the
  interview becomes a decision.
- **`plan.md`**: a series of numbered task groups (`## 1. …`, tasks `1.1`, `1.2`, …), one
  group per roadmap item where that fits, each ending in something that runs or a passing
  test. Reference decisions by number (D3). Last group is "Wrap up": run validation, tick
  the roadmap, commit.
- **`validation.md`**: unticked checkboxes, grouped (tests pass, manual run checks,
  no secrets tracked, housekeeping, …). Each check is concrete enough to tick without
  judgement: an exact command and its expected output where possible.

Keep the three files consistent: every in-scope item has tasks in the plan and a check in
validation; nothing out of scope sneaks into the plan.

## 6. Hand back

Don't commit. Tell the user the branch name, the folder path, and a 3–5 line summary
(scope, key decisions, anything left open), and ask them to review the files.
