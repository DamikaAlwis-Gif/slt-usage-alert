# SLT usage alert

Sends a short Telegram message about your SLT Fibre data usage, and alerts when a bucket
crosses a usage threshold.

> Work in progress. Full setup and configuration notes come with roadmap 5.1
> (`specs/roadmap.md`).

## Telegram setup

You need a bot token and your chat id. Both go in `.env` (git-ignored; copy it from
`.env.example`) on your machine, and later in the GitHub Actions secrets.

1. **Create the bot.** In Telegram, open [@BotFather](https://t.me/BotFather) and send `/newbot`.
   Choose a display name, then a username ending in `bot` (e.g. `my_slt_usage_bot`). BotFather
   replies with a token like `123456789:AAH…`. That is `TELEGRAM_BOT_TOKEN`. Keep it secret:
   anyone with it can send messages as your bot.
2. **Start a chat with it.** Open your new bot (the `t.me/…` link in BotFather's reply) and
   send it any message, e.g. `hi`. A bot cannot message you until you have written to it.
3. **Find your chat id.** In a browser, open
   `https://api.telegram.org/bot<TOKEN>/getUpdates` (your token in place of `<TOKEN>`).
   In the reply, find `"chat":{"id":123456789,…}`. That number is `TELEGRAM_CHAT_ID`.
   If `result` is empty, send the bot another message and reload.
4. **Fill in `.env`:**
   ```
   TELEGRAM_BOT_TOKEN=123456789:AAH…
   TELEGRAM_CHAT_ID=123456789
   ```
5. **Test it:**
   ```
   python -m slt_alert.main --dry-run         # prints what a check would send; sends and saves nothing
   python -m slt_alert.main                   # one check: sends any messages, saves state.json
   python -m slt_alert.main --now             # same, plus the morning summary whatever the time
   ```

If the token leaks, send `/revoke` to @BotFather to get a new one.
