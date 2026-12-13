# SLT usage alert

Tells you on Telegram how much SLT Fibre data you have left, and warns you before it runs out.
It runs by itself every hour on GitHub, for free. Your computer doesn't need to be on.

> **Unofficial.** Not made by or connected to SLT-Mobitel. It reads your own MySLT account the
> same way the MySLT website does, at most once an hour. Free to use under the
> [MIT license](LICENSE), with no guarantee.

- [What it does](#what-it-does)
- [How it works](#how-it-works)
- [Setup guide](#setup-guide)
- [Settings](#settings)
- [Day-to-day use](#day-to-day-use)
- [Fixing problems](#fixing-problems)
- [Costs and limits](#costs-and-limits)

## What it does

- 📊 **Morning summary**: once a day after 07:00. How much is left in each bucket, how much
  normal internet you have before it slows down, and a guess at when Main runs out.
- 🟠 **Warnings** the moment a bucket passes a warning point (checked every hour):
  - **Main**: at 50%, 75%, 90% and 100% used.
  - **Extra GB**: at 10, 5, 2, 1 and 0 GB left.
  - **Add-ons** (each one by name, e.g. Youth Add-on): at 75% and 100% used, with "renews in N days".
  - Each warning says what happens next, e.g. "Extra GB is used next".
- 🔄 **New billing cycle**: a short note when the new month starts and warnings start again.
- ⚠️ **Health alert**: if it can't read your MySLT account for 24 hours.
- 🤫 **Never spammy**: each warning comes once. It only comes again after the bucket refills
  (new month, add-on renewal, a bought pack).
- 💸 **Free, no server**: GitHub runs it; your passwords stay in GitHub's hidden settings.

Why it exists and the full rules: [`specs/mission.md`](specs/mission.md). The exact wording of
every message: [`specs/message-formats.md`](specs/message-formats.md).

## How it works

Every hour a free outside timer ([cron-job.org](https://cron-job.org)) presses this project's
**Run workflow** button, and GitHub lends the project a computer for about 20 seconds. On it, the app reads your
usage from MySLT (the same data the MySLT app shows), decides if anything is worth telling
you, sends it to Telegram, and saves a small notes file (`state.json`) so it remembers what it
already told you.

```mermaid
flowchart TD
    A["⏰ cron-job.org timer<br/>every hour at :17"] --> B["GitHub lends a computer"]
    B --> C["Load the notes from last time<br/>(state.json)"]
    C --> D["Log in to MySLT<br/>and read your usage"]
    D --> E["✅ Tell healthchecks.io<br/>'I'm alive'"]
    E --> F{"Anything new<br/>to tell you?"}
    F -- yes --> G["📱 Send Telegram message"]
    F -- no --> H["Stay quiet"]
    G --> I["Save the notes for next time"]
    H --> I
```

**Which message is sent when.** Several can come in one hour, in this order:

```mermaid
flowchart TD
    S["Hourly check"] --> R{"Could it read<br/>MySLT?"}
    R -- no --> RH{"No good read<br/>for 24 hours?"}
    RH -- yes --> RHm["⚠️ Can't read SLT usage"]
    RH -- no --> Q["Stay quiet, try next hour"]
    R -- yes --> F{"First run, or<br/>notes were lost?"}
    F -- yes --> FS["✅ Alerts running<br/>(only this message)"]
    F -- no --> N{"New billing<br/>month?"}
    N -- yes --> Nm["🔄 New billing cycle"]
    N --> W{"A bucket passed<br/>a warning point?"}
    Nm --> W
    W -- yes --> Wm["🟠 One warning per bucket"]
    W --> A{"Add-on details failing<br/>for 24 hours?"}
    Wm --> A
    A -- yes --> Am["⚠️ Can't read add-on details"]
    A --> M{"After 07:00 and<br/>no summary today?"}
    Am --> M
    M -- yes --> Mm["📊 Morning summary"]
```

For developers: the code layout and module rules are in
[`specs/architecture.md`](specs/architecture.md).

## Setup guide

About 30 minutes. Do the steps in order; each one ends with what you should see.

### What you need

- [ ] Your **MySLT login** (the email and password you use in the MySLT app or website)
- [ ] Your **SLT Fibre number** (e.g. `0112345678`)
- [ ] **Telegram** on your phone
- [ ] A **GitHub account**, with your own **private** copy of this project (Step 1)
- [ ] A computer with **Python 3.12** and **git**, and the GitHub command line `gh`
      (signed in with `gh auth login`)

### Step 1: Get the code

1. On this project's GitHub page, click **Use this template** → **Create a new repository**.
   Name it `slt-usage-alert` and choose **Private**: your run logs show your usage, and a private
   copy keeps them to you.
2. Open a terminal and run (with your own GitHub name in place of `<you>`):

```
git clone https://github.com/<you>/slt-usage-alert.git
cd slt-usage-alert
python3.12 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/pytest -q
```

✅ **You should see** a last line like `… passed in 0.5s`.

**Stuck?** If `venv` says `ensurepip is not available` (Ubuntu and Debian), install the missing
piece with `sudo apt install python3.12-venv`, delete the `.venv` folder and run the last three
lines again. If you use [uv](https://docs.astral.sh/uv/), `uv venv --python 3.12 --seed .venv`
does the same job as the `python3.12 -m venv .venv` line.

### Step 2: Add your MySLT details

Make your own settings file from the example:

```
cp .env.example .env
```

Open `.env` in a text editor and fill in:

| Setting | What to put |
| --- | --- |
| `SLT_USERNAME` | your MySLT login email |
| `SLT_PASSWORD` | your MySLT password |
| `SLT_SUBSCRIBER_ID` | your Fibre number with `94` in place of the first `0`, no spaces: `011 234 5678` becomes `94 11 234 5678`, typed as `94XXXXXXXXX` with your digits |
| `SLT_CLIENT_ID` | a public code the MySLT website uses (see below) |

`.env` stays on your computer only. Git ignores it, so it is never uploaded.

**Finding `SLT_CLIENT_ID`.** MySLT's website sends this code with every request. It is the same
for everyone and sometimes changes. To find it (confirm these steps next time you do it):

1. In Chrome or Firefox, open the MySLT website and **don't** log in yet.
2. Open the developer tools (`F12`) and pick the **Network** tab.
3. Log in. In the list, click a request to `omniscapp.slt.lk` (e.g. `Login`).
4. Under **Request Headers**, find `X-IBM-Client-Id`. Its value is your `SLT_CLIENT_ID`.

> ⚠️ Copy only that one value. Never paste a whole request, or its headers, anywhere
> (not into chat, not into an issue): they can hold your live login token.

✅ **You should see** your data when you run:

```
.venv/bin/python -m slt_alert.main --dump
```

It prints your usage reply with your number hidden as `***`. If it says `Login rejected`,
check the username and password.

### Step 3: Make your Telegram bot

A bot is a Telegram account the app sends messages from.

1. In Telegram, open [@BotFather](https://t.me/BotFather) and send `/newbot`.
2. Give it any name, then a username ending in `bot` (e.g. `my_slt_usage_bot`).
3. BotFather replies with a **token** like `123456789:AAH…`. Put it in `.env` as
   `TELEGRAM_BOT_TOKEN`. Keep it secret: anyone with it can send messages as your bot.
4. Open your new bot (the `t.me/…` link in BotFather's reply) and send it `hi`.
   A bot can't message you until you've written to it first.
5. In a browser, open `https://api.telegram.org/bot<TOKEN>/getUpdates` (your token instead of
   `<TOKEN>`). Find `"chat":{"id":123456789` in the reply. Put that number in `.env` as
   `TELEGRAM_CHAT_ID`. If you see `"result":[]`, send the bot another message and reload.

If the token ever leaks, send `/revoke` to @BotFather to get a new one.

### Step 4: Try it on your computer

See what it would send, without sending anything:

```
.venv/bin/python -m slt_alert.main --dry-run --now
```

✅ **You should see** `✅ SLT usage alerts running` and your buckets printed. That's the
"first time" message: the app has no notes yet, and a dry run never saves any, so it shows this
every time until a real run.

Optional: run `.venv/bin/python -m slt_alert.main --now` to really send it to your phone. Run it
again and you get the `📊 SLT data · …` morning summary instead. (These notes stay on your
computer; GitHub keeps its own.)

### Step 5: Give GitHub your settings

GitHub can't see your `.env`, so you copy the same values into its **secrets** (passwords
GitHub keeps hidden; nobody can read them back, not even you).

On github.com, open the repository → **Settings** → **Secrets and variables** → **Actions**.

On the **Secrets** tab, click **New repository secret** for each of these, with the same value
as in your `.env`:
`SLT_USERNAME`, `SLT_PASSWORD`, `SLT_SUBSCRIBER_ID`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`,
`SLT_CLIENT_ID`. (`SLT_CLIENT_ID` isn't really secret, but a secret keeps it out of the run logs,
which anyone can read if the repository is public.)

Or, in a normal terminal inside the project folder, run `gh secret set SLT_PASSWORD` (and so on)
and paste the value when it asks.

> ⚠️ Don't type these at Claude Code's `!` prompt: it can't take the pasted value and saves an
> empty secret.

✅ **You should see** six secrets listed (names only, never the values).

### Step 6: Set up the "is it still running?" alarm

[healthchecks.io](https://healthchecks.io) is a free service that warns you when the hourly check
stops. The app tells it "I'm alive" after every good read; if that goes quiet for about 2 hours,
healthchecks.io alerts you.

1. Sign up (free plan) and create a check called `slt-usage-alert`.
2. Under **Schedule** choose **Simple**: **Period 1 hour**, **Grace time 1 hour**.
3. Under **Integrations**, keep email on (add Telegram if it's offered).
4. Copy the check's **Ping URL** (`https://hc-ping.com/…`) and add it as a GitHub secret named
   `HEALTHCHECK_URL` (same place as Step 5). Copy the whole URL, starting with `https://`.

✅ **You should see** seven secrets on GitHub now. This one is optional: without it everything
works, you just don't get this alarm.

### Step 7: Get an email if a run breaks

On github.com: your profile picture → **Settings** → **Notifications** → **Actions** →
choose **Only notify for failed workflows**.

### Step 8: Start it

On github.com, open the repository → **Actions** → **check** (left side) → **Run workflow** →
**Run workflow**. Or in a terminal:

```
gh workflow run check.yml
```

✅ **You should see**, within a minute:

- a green ✅ run on the Actions page,
- `✅ SLT usage alerts running` on Telegram,
- the healthchecks.io check turn green ("up").

Next, make it run by itself every hour (Step 9).

### Step 9: Turn on the hourly timer

GitHub has its own timer, but it doesn't promise to use it (for this project it never started),
and in a public repository it switches the whole workflow off after 60 days without a commit. So
the workflow has no timer of its own, and a free outside service,
[cron-job.org](https://cron-job.org), presses the **Run workflow** button for you every hour. It
needs a GitHub token: a key that can only start this one workflow.

**Make the token (fine-grained, not classic).** A classic token would open every repository you
own; a fine-grained one opens only this one, and only the Run button.

1. Open <https://github.com/settings/personal-access-tokens/new>.
2. **Token name** `cron-job.org SLT check`; **Expiration** 1 year (put a renewal reminder in
   your calendar).
3. **Repository access**: **Only select repositories** → `slt-usage-alert`.
4. **Permissions** → **Repository permissions** → **Actions**: **Read and write** (on the newer
   page: **+ Add permissions** → tick **Actions** → **Read and write**). Not "Workflows": that one
   edits workflow files and isn't needed. GitHub adds **Metadata: Read-only** by itself.
5. **Generate token** and copy it (it starts with `github_pat_` and is shown only once).

Paste the token only into cron-job.org: never into a chat, a file or this repository.

**Set up the timer.**

1. Sign up at [cron-job.org](https://cron-job.org) (free). In your account settings set the
   **Time zone** to **Asia/Colombo**.
2. **Cronjobs** → **Create cronjob** → **Import from cURL**. Copy this line into a notepad,
   replace `PASTE_TOKEN_HERE` with your token, and paste it in:

   ```
   17 * * * * curl -X POST -H "Accept: application/vnd.github+json" -H "Authorization: Bearer PASTE_TOKEN_HERE" -H "X-GitHub-Api-Version: 2022-11-28" -H "Content-Type: application/json" -H "User-Agent: slt-usage-alert" -d '{"ref":"main"}' https://api.github.com/repos/<you>/slt-usage-alert/actions/workflows/check.yml/dispatches
   ```

   Use your own GitHub name in place of `<you>`. `17 * * * *` means minute 17 of every hour
   (Sri Lanka time, because of the time zone).
3. Check the imported job: **POST**, five headers, body `{"ref":"main"}`, schedule minute 17.
   Turn on **notify me when execution fails**.
4. Click **Test run**.

✅ **You should see** `204 No Content` (204 means "accepted"; GitHub sends no text back), and a
new green **check** run on the Actions page a few seconds later. Then **Save** the job.

If the test run shows something else:

| Test run shows | It means | Do this |
| --- | --- | --- |
| `401` | The token is wrong or deleted | Copy it again: `Bearer`, one space, the whole token |
| `403` | The token can't press Run | Token → **Actions: Read and write**, repository `slt-usage-alert` |
| `404` | Wrong address | Check your GitHub name and `check.yml` in the URL |
| `422` | Wrong body | The body must be exactly `{"ref":"main"}` |

From now on it runs by itself every hour at :17 (Sri Lanka time). Runs it starts look like
ones you started by hand on the Actions page; that's normal.

### You're done

- [ ] Step 1: tests pass on your computer
- [ ] Step 2: `--dump` shows your usage
- [ ] Step 3–4: `--dry-run --now` prints the "alerts running" message
- [ ] Step 5–6: seven secrets on GitHub
- [ ] Step 7: failure emails on
- [ ] Step 8: the set-up message arrived on Telegram
- [ ] Step 9: cron-job.org's test run shows `204` and saves

Tomorrow after 07:00 you'll get your first morning summary.

## Settings

All the warning points and times live in `config.yaml`. To change one: edit the file, then
commit and push it to `main`. The next hourly run uses the new value.

| Setting | What it does | Allowed values | Default |
| --- | --- | --- | --- |
| `timezone` | Your local time, used for "07:00" and dates | a time zone name | `Asia/Colombo` |
| `thresholds.main` | % used of Main that sends a warning | whole numbers 1–100 | `[50, 75, 90, 100]` |
| `thresholds.addons` | % used of each add-on that sends a warning | whole numbers 1–100 | `[75, 100]` |
| `thresholds.extra_gb_left` | GB left of Extra GB that sends a warning (0 = used up) | numbers 0 or more | `[10, 5, 2, 1, 0]` |
| `summary.after` | The morning summary comes with the first check at or after this time | `"HH:MM"`, 24-hour | `"07:00"` |
| `health.alert_after_hours` | How long without a good read before the health alert (also used for the add-ons warning) | hours | `24` |
| `buckets` | Which buckets to show, in this order (Bonus only appears in the summary) | any of `main`, `extra_gb`, `addons`, `bonus` | `[main, extra_gb, addons, bonus]` |

Example: to get a Main warning at 80% too, change `main: [50, 75, 90, 100]` to
`main: [50, 75, 80, 90, 100]`.

If a value is wrong, the run stops with `Config error: …` and shows red on GitHub (and you get
the failure email). Fix the file and push again.

The other settings are the six from Steps 2–6, plus the optional `HEALTHCHECK_URL`. On your
computer they live in `.env`; on GitHub, in secrets.

**Command options** (on your computer: `.venv/bin/python -m slt_alert.main …`):

| Option | What it does |
| --- | --- |
| *(none)* | One check: sends anything that's due and saves `state.json` |
| `--dry-run` | Prints what it would send. Sends and saves nothing |
| `--now` | Also sends the morning summary now, whatever the time |
| `--dump` | Prints one MySLT reply with your details hidden: `--dump usage` (default), `--dump addons`, `--dump extragb`. Can't be mixed with the others |

## Day-to-day use

You don't need to do anything: it runs every hour by itself. These help when you're curious or
something looks off. Everything here also works on github.com under **Actions** → **check**.

| I want to… | Command |
| --- | --- |
| Get a summary right now | `gh workflow run check.yml -f now=true` |
| Test a run without sending or saving anything | `gh workflow run check.yml -f dry_run=true` |
| See the recent runs | `gh run list --workflow check.yml` |
| Read what a run printed | `gh run view <run id> --log` (from the list above) |
| Read only why a run failed | `gh run view <run id> --log-failed` |
| Pause it (e.g. while fixing something) | `gh workflow disable check.yml` |
| Start it again | `gh workflow enable check.yml` |
| Check if it's paused | `gh workflow list --all` (`active` or `disabled_manually`) |
| See the saved notes in GitHub's cache | `gh cache list --key slt-state-` |
| Change a warning point or time | edit `config.yaml`, commit, push (see [Settings](#settings)) |

**What a run prints** (in the "Check usage" step of its log): `Sent 1 message(s).`,
`Nothing to send.`, or `Read failed: …` when MySLT couldn't be read. Each run's page also shows a
one-line report, e.g. `Main 62% used · Extra GB 8.4 GB left · sent 0 messages`.

**The cache.** GitHub wipes its computer after each run, so the notes (`state.json`) are kept in
GitHub's *cache*: a small storage box that survives between runs. Each run loads the newest copy
and saves a new one (named like `slt-state-20261212-3-1`: date, run number, attempt). Old copies
disappear by themselves after 7 days. If they're all gone, the next run starts fresh and sends
the `✅ SLT usage alerts running` message again. That's harmless.

**Who tells you when something breaks:**

```mermaid
flowchart LR
    P1["A run crashes<br/>(red ❌ on GitHub)"] --> E1["📧 GitHub email<br/>within minutes"]
    P2["The hourly timer stops"] --> E2["🚨 healthchecks.io alert<br/>after about 2 hours"]
    P3["Can't log in to MySLT"] --> E2
    P3 --> E3["⚠️ Telegram health alert<br/>after 24 hours"]
```

healthchecks.io alerts arrive by email (Telegram to be confirmed after the first week). GitHub's
failure email goes to your GitHub email address (to be confirmed after the first week).

## Fixing problems

| You see… | It means… | Do this |
| --- | --- | --- |
| `⚠️ Can't read SLT usage … login rejected` | Your MySLT password changed, or MySLT changed its client code | Update the `SLT_PASSWORD` secret. If that wasn't it, find `SLT_CLIENT_ID` again (Step 2) and update that secret |
| `⚠️ Can't read SLT usage … MySLT gateway error` or `timeout` | MySLT itself is down | Nothing. It fixes itself when MySLT is back |
| `⚠️ Can't read add-on details` | Only the add-ons list can't be read | Nothing. Main and Extra GB warnings keep working |
| healthchecks.io says the check is **down** | No good read for about 2 hours | Open **Actions**: no recent runs → check the job's history on cron-job.org (`401`: the token expired, make a new one, Step 9) and `gh workflow enable check.yml`; red runs → open the log |
| A red ❌ run and a GitHub email | The run crashed: a settings mistake (`Config error`), Telegram failing, or a bug | `gh run view <run id> --log-failed` shows why |
| `Missing required environment variables: …` in a log | A secret is missing on GitHub | Add the names it lists (Step 5) |
| `Ping failed: InvalidURL` in a log | `HEALTHCHECK_URL` isn't a full `https://…` address | Set the secret again with the whole Ping URL (Step 6) |
| A second `✅ SLT usage alerts running` message | The saved notes were lost (cache emptied) | Nothing. It starts fresh, without a burst of warnings |
| No runs at :17 | cron-job.org isn't pressing the button | Open the job on cron-job.org: is it on? Its history shows GitHub's answer; fix it with the Step 9 table |

## Costs and limits

- **GitHub:** free and unlimited for public repositories. A private one gets about 2,000
  minutes a month; this uses about 720 (one short run an hour; each run counts as at least 1
  minute). Check under **Settings** → **Billing**.
- **Timing:** cron-job.org starts runs on the minute. A run that starts late is fine: "after
  07:00" means the first check at or after 07:00.
- **cron-job.org:** free. The token expires after a year: make a new one (Step 9) and paste it
  into the job's `Authorization` header before then.
- **Cache:** notes unused for 7 days are deleted. Hourly runs keep them in use.
- **healthchecks.io:** the free plan (20 checks) is plenty; this uses one.
- **MySLT:** checks your own account at most once an hour, with a few retries if it's busy.
