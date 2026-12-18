# APTIS Content Master Bot

Private Telegram content workflow for **APTIS_FOR_TEACHERSS** and **Aptis Master**.

## MVP scope
- Admin-reviewed drafts: generated content is sent to the administrator first.
- Approve / reject controls before anything is published.
- Daily C1 vocabulary batches (two batches, six items each).
- Original Aptis-style practice material; never represented as official or leaked exam content.
- Channel publishing only after approval.
- Schedule and channel are configurable through environment variables initially; an admin settings UI is planned.

## Setup
1. Create a Telegram bot with [@BotFather](https://t.me/BotFather).
2. Add the bot to the target channel as an administrator with permission to post.
3. Copy `.env.example` to `.env` and fill in the values.
4. Install Python 3.11+ and dependencies: `pip install -r requirements.txt`.
5. Run: `python -m app`.

## Required environment
- `TELEGRAM_BOT_TOKEN`: BotFather token. Keep it secret; never commit it.
- `ADMIN_USER_IDS`: comma-separated Telegram numeric user IDs allowed to review drafts.
- `CHANNEL_ID`: target channel username (for example `@APTIS_FOR_TEACHERSS`) or numeric chat ID.
- `OPENAI_API_KEY`: API key for the configured OpenAI-compatible generation endpoint.
- `OPENAI_BASE_URL` (optional): defaults to OpenAI API.
- `OPENAI_MODEL`: model identifier.

## Safety and publishing
The bot must not publish generated content without an explicit administrator approval callback. Draft generation must use original questions and explanations based on public Aptis task conventions. Do not use copyrighted or leaked exam materials.

## Deployment
The initial scaffold is designed for a persistent Python worker (for example, a Render Background Worker). Deployment and any paid hosting resources are separate steps and require explicit approval.
