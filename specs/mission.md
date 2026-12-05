# Mission

## Problem

SLT Fibre (SLT-Mobitel) gives no warning before a data bucket runs out. The first sign is
slow or blocked internet. The MySLT app shows usage, but only when you open it.

## Mission

Send me a short Telegram message every morning showing where my SLT data stands, and alert
me the moment any bucket crosses a usage threshold. It should run for free and need no
server to maintain.

## Users

One person: the account holder. One SLT login, one Telegram chat.

## What it does (v1)

| Message | When |
| --- | --- |
| Morning summary | Once a day, first run at or after 07:00 SLST. Remaining GB and % used per bucket, plus a run-out forecast line. |
| Threshold alert | When a bucket's % used crosses a threshold not yet alerted this billing cycle. Defaults: 50, 75, 90, 100%. |
| Night data available | Once a night, first run inside 00:00–07:00 SLST, if night data remains. |
| Cycle reset | When a new billing cycle is detected. |
| Health | When MySLT has not been read successfully for 24 hours. |

Tracked buckets: **main quota, night-time data, extra GB, add-ons (VAS), bonus data**.

## Principles

1. **Simple over clever.** Few files, few rules, no stored history. When in doubt, leave it out.
2. **Never spam.** Each alert fires once per cycle (thresholds) or once per day (summary, night).
   A first run or a lost state records the current position without sending a burst of alerts.
3. **Fail loud, not noisy.** A single transient failure stays silent; 24 hours of failure sends
   one health alert.
4. **Own account only.** Read only my own data, poll at most hourly, back off on errors.
5. **Configuration over code.** Thresholds and times live in `config.yaml`; secrets live only
   in GitHub Actions secrets, never in the repo.

## Non-goals (v1)

- No dashboard or web UI. Telegram is the interface.
- No multiple accounts or users.
- No bills or payments.
- No interactive bot commands (`/usage`): they need an always-on process.
- No evening heads-up before the night window.

## Prior art

An upgraded Python port of [ri7in/myslt-alerts](https://github.com/ri7in/myslt-alerts) (MIT, Node,
WhatsApp, fixed-GB steps). We reuse its MySLT API knowledge and its Actions-cache state pattern,
and add Telegram, percentage thresholds, night/extra-GB/bonus buckets and a forecast.

Design doc: https://claude.ai/artifact/M9anDiGQc6fRfsCxtKrQUc
