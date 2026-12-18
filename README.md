# APTIS Content Master Bot

Private Telegram content workflow for **APTIS_FOR_TEACHERSS** and **Aptis Master**.

## Current MVP
- Admin-only draft generation and review.
- Persistent SQLite draft storage (pending, publishing, published, rejected).
- Approve, reject, and edit controls; edited drafts return to pending review.
- Two configurable daily C1 vocabulary draft jobs. They are disabled until an admin sets times.
- Scheduled drafts are sent to administrators for approval; they are never auto-published.
- Telegram-safe plain-text publishing split into messages below the platform limit.
- Original Aptis-style practice material; never represented as official, leaked, or guaranteed exam content.

## Available bot commands
- `/draft vocabulary`, `/draft reading`, `/draft writing`, `/draft speaking`, `/draft grammar`, `/draft vocabulary_mock`
- `/schedule 09:00 18:00` — example only; choose your preferred two times. Uses `Asia/Tashkent` by default.
- `/schedule_off` — disables automatic vocabulary drafts.
- `/cancel` — cancels an active draft edit.

## Setup
1. Create a Telegram bot with [@BotFather](https://t.me/BotFather).
2. Add the bot to the target channel as an administrator with permission to post.
3. Copy `.env.example` to `.env` and fill in the values.
4. Install Python 3.11+ and dependencies: `pip install -r requirements.txt`.
5. Run: `python -m app`.

## Environment
- `TELEGRAM_BOT_TOKEN`: secret from BotFather; do not commit it.
- `ADMIN_USER_IDS`: comma-separated Telegram numeric user IDs.
- `CHANNEL_ID`: channel username or numeric chat ID.
- `OPENAI_API_KEY`, `OPENAI_BASE_URL`, `OPENAI_MODEL`: generation provider settings.
- `TIMEZONE`: defaults to `Asia/Tashkent`.
- `DATABASE_PATH`: SQLite file path; defaults to `data/aptis_content_bot.sqlite3`.

## Content integrity
Generated material is original educational practice inspired by publicly known Aptis task formats. It is not official Aptis content and is not copied from real exam papers. Nothing is published without an explicit administrator approval action.

## Not yet implemented
HTML mock builders/downloads, persistent FSM state for an edit in progress, and production deployment. Deployment and any paid hosting resources require separate explicit approval. For persistent storage in production, mount a persistent disk or use a managed database; the default SQLite file is local to the running instance.
