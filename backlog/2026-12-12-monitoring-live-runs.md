# Monitoring the live GitHub Actions runs

Discussed 2026-12-12, during Phase 3a. **Not decided.** To be settled in the Phase 4 spec
(roadmap 4.1, 4.3, 4.4), which records the decision; this file keeps the discussion.

## The question

Once live, GitHub Actions runs the app every hour (cron `35 * * * *` UTC = :05 SLST) with no one
watching. How do we find out when something goes wrong?

## What can go wrong

| Kind | What happens | What GitHub shows |
| --- | --- | --- |
| **A. Run crashes** | Starts, then stops with an error (bug, Telegram send fails) | Red ❌ |
| **B. Run never starts** | GitHub stops running the job (outage, disabled, minutes used up, repo archived) | Nothing: no run at all |
| **C. Run can't read MySLT** | Login rejected or gateway error; with roadmap 4.3's plan the run exits 0 | Green ✅ |

## Options

1. **GitHub failure notifications.** Settings → Notifications → Actions → "Only notify for failed
   workflows" (email, plus push via GitHub Mobile). For scheduled runs GitHub notifies whoever last
   edited the cron line. No code. Catches A, misses B and C.
2. **Telegram on failure.** Last workflow step with `if: failure()` sends "run failed" with the
   existing bot secrets. Catches A on the phone; misses B, C, and crashes caused by Telegram itself.
   Open point: this message text would live in the workflow, not `messages.py`, which breaks the
   "only `messages.py` writes message text" rule; it must be decided and added to
   `message-formats.md` first.
3. **Dead-man's switch** (e.g. healthchecks.io, Cronitor, Better Stack). Each run pings a secret URL;
   the service alerts if no ping arrives within a grace period. Catches B. If the ping is sent
   **only after a successful MySLT read** (in `main.py`, with `requests`, no new dependency), it also
   catches C. Grace period ~2 h, because GitHub often starts cron runs 5–30 min late and sometimes
   skips one. Cost: one outside service; the ping URL goes in GitHub Secrets.
4. **Daily summary as heartbeat.** No 07:05 summary means something broke. Catches A, B and C, but
   only once a day, and only if the missing message is noticed.
5. **Health alert** (roadmap 4.3, in-app). MySLT unread for 24 h → Telegram alert with the error
   category. Catches C; misses B, because it runs inside the job.
6. **One-line report per run** in `$GITHUB_STEP_SUMMARY`, e.g. `Main 62% used · Extra GB 8.4 GB left ·
   sent 0 messages`. Shows wrong decisions; it is something to read, not an alert. Most useful during
   the go-live week (4.4).
7. **Checking by hand.** Actions tab, `gh run list --workflow check.yml --limit 24`,
   `gh run view --log`, Settings → Billing for minutes used.

### When each option tells you (problem starts Mon 10:05 SLST)

| Problem | 1 Email | 2 Telegram | 3 Dead-man | 4 Summary | 5 Health |
| --- | --- | --- | --- | --- | --- |
| A: code bug, run crashes | Mon 10:10 | Mon 10:06 | — | Tue 07:05 | — |
| A: Telegram broken | Mon 10:10 | — | — | Tue 07:05 | — |
| B: GitHub stops running it | — | — | Mon ~12:05 | Tue 07:05 | — |
| C: MySLT login broken | — | — | Mon ~12:05 (ping after read) | Tue 07:05 | Tue ~10:05 |

## When the MySLT login fails: red or green?

Today a failed read prints `Read failed: …` and exits 1 (red); roadmap 4.3 plans exit 0 plus
the health alert.

- **Way A: throw the error (exit 1, red).** Options 1 and 2 alert within ~1 h, and the log shows why.
  But every broken run is red: about one email an hour until it is fixed (e.g. ~10 emails if broken
  09:30–20:00), and a short MySLT outage (one failed run after the 3 retries) gives a false alarm.
- **Way B: stay green and use the ping (exit 0, option 3).** One alert after 2 h of missed pings; a
  single bad hour is ignored. The alert says "no ping", not why.

Example, a short outage Mon 10:00–10:40: Way A gives one false alarm at 10:05; Way B stays silent
(only one ping missed).

**Recommendation at the time:** Way B, with options 1 + 3 (ping only after a successful read) on top of
4 and 5, and 6 for the go-live week. Every row in the table above then reaches the account holder
within about 2 h, at no cost. Option 2 only if its message-text boundary issue is settled.

## Logs

Every run's printed output (`Read failed: login rejected`, `Sent 1 message(s).`, `Nothing to send.`)
is kept by GitHub: Actions → run → step, or `gh run view --log`. Kept 90 days by default; private repo,
so only the owner sees them; never contains secrets (only error categories are printed).

Logs record what happened but nobody is told: the alert says **that** something is wrong, the log
says **why**. With Way B, a failed read could also send the error category to the service's
"log only" endpoint (records text, raises no alarm), so the "no ping" alert page shows the last
`Read failed: …` lines without opening GitHub.

## Facts to check in the Phase 4 spec

- healthchecks.io: free-tier limits, the exact "log only" endpoint, whether alerts include the last
  logged text, Telegram as an alert channel.
- GitHub: notifications for scheduled runs (who receives them), log retention for private repos.
- Free minutes: private repos get 2,000 min/month; hourly runs ≈ 720 runs, each billed as at least
  1 min ≈ 720 min/month.
- Scheduled workflows are disabled after 60 days without activity only in **public** repos; the plan
  is a private repo (4.4).
