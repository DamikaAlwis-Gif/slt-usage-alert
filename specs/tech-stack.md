# Tech stack

| Area | Choice | Why |
| --- | --- | --- |
| Language | Python 3.12 | Simple HTTP and date handling; preinstalled on GitHub runners. |
| HTTP | `requests` | One dependency, well known. |
| Config | `config.yaml` via `PyYAML` | Easy to read and edit by hand. |
| Timezone | `zoneinfo` (stdlib), `Asia/Colombo` | No extra dependency. GitHub cron runs in UTC. |
| Tests | `pytest` | Pure-logic tests with no network. |
| Scheduler | cron-job.org (hourly) calling GitHub Actions `workflow_dispatch` | Free, no server; GitHub's own `schedule` never fired. |
| State | `state.json` kept in the GitHub Actions cache | No commits back to the repo; same pattern as myslt-alerts. |
| Notifications | Telegram Bot API `sendMessage` | Free, instant push, one HTTPS call. |
| Data source | MySLT backend (unofficial) | No official SLT API exists. |
| Secrets | GitHub Actions secrets; local `.env` (git-ignored) | Credentials never in the repo. |

## Runtime dependencies

```
requests
PyYAML
```

Dev only: `pytest`. Nothing else: no frameworks, no database, no Docker.

## External interfaces

### MySLT API (unofficial)

- Base URL: `https://omniscapp.slt.lk/slt/ext/api`
- Header on every call: `X-IBM-Client-Id: <SLT_CLIENT_ID>` (public value from SLT's web bundle;
  kept in a repo secret, so public run logs don't show it; it has rotated before)
- `POST /Account/Login`: form fields `username`, `password`, `channelID=WEB` → `accessToken`
- `GET /BBVAS/UsageSummary?subscriberID=94XXXXXXXXX`: `Authorization: Bearer <token>`
- `GET /BBVAS/GetDashboardVASBundles?subscriberID=…`: one `usageDetails` line per add-on
  (name, limit, used, `expiry_date` = next renewal, `subscriptionid`). Read by `--dump addons`;
  used for alerts from Phase 3b.
- `GET /BBVAS/ExtraGB?subscriberID=…`: one `usageDetails` line per 5 GB pack, each with its own
  `expiry_date`; values are numbers, not strings. Read by `--dump extragb` only.

Known quirks: volumes are strings (`"100.0"`); `errorMessege` is misspelled; check `isSuccess`;
the gateway may return `{"httpCode":"500","httpMessage":"URL Open error"}`, which means retry;
`expiry_date` is `DD-MMM` with no year; `reported_time` has no timezone (assume UTC+5:30);
`percentage` appears to be the share *remaining*, so ignore it and compute our own.

Reference: [myslt-alerts docs/myslt-api.md](https://github.com/ri7in/myslt-alerts/blob/main/docs/myslt-api.md)

### healthchecks.io (dead-man's switch)

- `GET <HEALTHCHECK_URL>` after each successful MySLT read: "still alive".
- `POST <HEALTHCHECK_URL>/log` with `Read failed: <reason>`: recorded text, status unchanged.
- Free plan; the check alerts when no ping arrives within period + grace (1 h + 1 h).

### Telegram Bot API

- `POST https://api.telegram.org/bot<TOKEN>/sendMessage` with `chat_id`, `text` → `{"ok": true}`

## Configuration

| Name | Where | Purpose |
| --- | --- | --- |
| `SLT_USERNAME` | Secret | MySLT login (email) |
| `SLT_PASSWORD` | Secret | MySLT password |
| `SLT_SUBSCRIBER_ID` | Secret | Fibre number as `94XXXXXXXXX` |
| `TELEGRAM_BOT_TOKEN` | Secret | From @BotFather |
| `TELEGRAM_CHAT_ID` | Secret | Your chat id |
| `SLT_CLIENT_ID` | Variable | MySLT gateway client id |
| `HEALTHCHECK_URL` | Secret, optional | healthchecks.io ping URL; unset (e.g. locally) → no ping |

## Constraints

- GitHub Actions free plan on a private repo: 2,000 min/month. About 750 min/month is expected
  (hourly runs, about 30 s each, billed as 1 min).
- Cron is best-effort and may run late; logic must use "first run at or after" times, not exact ones.
- Actions cache entries unread for 7 days are evicted. Hourly runs keep the entry in use.
