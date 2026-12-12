# Mission

## Problem

SLT Fibre (SLT-Mobitel) gives no warning before a data bucket runs out. The first sign is
slow or blocked internet. The MySLT app shows usage, but only when you open it.

## Mission

Send me a short Telegram message every morning showing where my SLT data stands, and alert
me as soon as a bucket passes a warning point (checked hourly). It should run for free and need no
server to maintain.

## Users

One person: the account holder. One SLT login, one Telegram chat.

## What it does (v1)

| Message | When |
| --- | --- |
| Morning summary | Once a day, first run at or after 07:00 SLST. What is left per bucket, how much internet is left before it slows (Main + Extra GB), and a run-out forecast line. |
| Warning | When a bucket passes a warning point: Main at 50, 75, 90, 100% used; Extra GB at 10, 5, 2, 1, 0 GB left; Add-ons at 75, 100% used. Each warning says what happens next. |
| New billing cycle | When a new billing cycle is detected. |
| Health | When MySLT has not been read successfully for 24 hours. |

Tracked buckets: **Main, Extra GB, Add-ons (VAS), Bonus** (Bonus in the summary only). SLT uses
Main first, then Extra GB; the internet slows only when both are finished. Add-ons work only for
certain apps.

## Principles

1. **Simple over clever.** Few files, few rules, no stored history. When in doubt, leave it out.
2. **Never spam.** Each warning point alerts once per crossing and is re-armed only when the
   bucket refills (a new month, an add-on renewal, a bought pack); the summary comes once a day.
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
- No night-data alert: the account has no night bucket.

## Prior art

An upgraded Python port of [ri7in/myslt-alerts](https://github.com/ri7in/myslt-alerts) (MIT, Node,
WhatsApp, fixed-GB steps). We reuse its MySLT API knowledge and its Actions-cache state pattern,
and add Telegram, warning points per bucket, Extra GB / Add-ons / Bonus buckets and a forecast.

Design doc: https://claude.ai/artifact/M9anDiGQc6fRfsCxtKrQUc
