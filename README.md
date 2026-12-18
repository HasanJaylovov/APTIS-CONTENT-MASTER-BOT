# APTIS Content Master Bot

Private Telegram content workflow for **APTIS_FOR_TEACHERSS** and **Aptis Master**.

## Current MVP
- Admin-only draft generation and review.
- Authenticated, read-only FastAPI monitoring panel for draft history and daily vocabulary schedule settings. All content review and approval happens in Telegram.
- Persistent SQLite draft storage (pending, publishing, published, rejected).
- Telegram inline buttons for approving or rejecting drafts; text editing is performed in the Telegram bot.
- HTML mock files are sent to the requesting administrator for download and inspection before approval.
- HTML mock drafts cannot be edited as plain text; regenerate a mock or reject it.
- Two configurable daily C1 vocabulary draft jobs. They are disabled until an admin sets times.
- Scheduled vocabulary drafts go to administrators for approval; they are never auto-published.
- Self-contained interactive HTML mocks for Reading, Writing, Speaking, Grammar, Vocabulary, and Listening.
- Approved HTML mocks are uploaded to the Telegram channel as downloadable .html files.

## Bot commands
- `/draft vocabulary`, `/draft reading`, `/draft writing`, `/draft speaking`, `/draft grammar`, `/draft vocabulary_mock`
- `/mock reading`, `/mock writing`, `/mock speaking`, `/mock grammar`, `/mock vocabulary`
- `/mock listening` — generate 17 C1 listening questions, then upload the matching MP3 (up to 14 MB); the bot embeds it into the HTML file.
- `/schedule HH:MM HH:MM` — configure two daily C1 vocabulary drafts in the configured timezone.
- `/schedule_off` — disable automatic drafts.
- `/pending` — list the latest pending drafts after a bot restart or missed notification.
- `/review DRAFT_ID` — reopen a pending draft and its approval controls.
- `/cancel` — cancel an active text-draft edit or Listening MP3 upload.

## HTML mock features
- Reading: passage, multiple-choice questions, timer, answer checking, explanations and score.
- Writing: timed response editor, live word counter, assessment focus and revealable C1 sample answer.
- Speaking: preparation/response timers, prompt, browser microphone recording (where supported), and revealable sample answer.
- Grammar/Vocabulary: 15 C1-level MCQs, countdown timer, answer checking, explanations and score.
- Listening: 17 original C1 questions, an MP3 embedded directly into the HTML file, audio controls, countdown timer, answer checking, explanations, score, and a revealable transcript.
- All content and scripts are embedded in each single HTML file. No external fonts, scripts, or TTS services are required.

## Setup
1. Create a Telegram bot with [@BotFather](https://t.me/BotFather).
2. Add the bot to the target channel as an administrator with permission to post.
3. Copy `.env.example` to `.env` and fill in the values.
4. Install Python 3.11+ and dependencies: `pip install -r requirements.txt`.
5. Run the Telegram bot: `python -m app`.
6. To run the optional monitoring web panel, set `ADMIN_PANEL_USERNAME` and a strong `ADMIN_PANEL_PASSWORD`, then run `python -m app.admin_panel`. It displays draft history and schedule settings only. Review, edit, approve and reject content through the Telegram bot.

## Environment
- `TELEGRAM_BOT_TOKEN`: secret from BotFather; do not commit it.
- `ADMIN_USER_IDS`: comma-separated Telegram numeric user IDs.
- `CHANNEL_ID`: channel username or numeric chat ID.
- `OPENAI_API_KEY`, `OPENAI_BASE_URL`, `OPENAI_MODEL`: generation provider settings.
- `TIMEZONE`: defaults to `Asia/Tashkent`.
- `DATABASE_PATH`: SQLite file path; defaults to `data/aptis_content_bot.sqlite3`.
- `ADMIN_PANEL_USERNAME` and `ADMIN_PANEL_PASSWORD`: separate credentials for the web admin panel. Keep the panel behind HTTPS; do not expose it over plain HTTP.

## Content integrity and deployment
Generated material is original educational practice inspired by publicly known Aptis task formats. It is not official Aptis content and is not copied from real exam papers. Nothing is published without an explicit administrator approval action.

For production use, mount persistent storage or use a managed database. SQLite stored on an ephemeral instance filesystem can be lost during redeploy. The scheduler runs inside the bot process, so use exactly one worker instance unless a distributed scheduler/lock is added. Render deployment and any paid resources require separate explicit approval; none are created by this repository work. Aptis Master production is not modified.

## Remaining work
- Admin MP3 upload and self-contained Listening HTML mock builder are implemented; runtime verification with a real Telegram upload remains pending.
- Automated tests and runtime verification with Telegram/API credentials.
- Admin panel statistics, daily publishing reports, audit history, and persistent FSM state for edits in progress.
