# APTIS Content Master Bot

Telegram-first content generation bot. Scheduled automatic publishing is currently routed to the test channel **@educationmarkazi**; the main channel is not targeted.

## How it runs without a paid always-on server

- GitHub Actions starts a short-lived worker on a schedule; there is no Render service.
- Each run checks Telegram updates, processes admin button presses and exits.
- Neon PostgreSQL stores drafts, settings, Telegram update offsets, and in-progress admin workflows.
- The bot does not need to run 24/7. Admin actions may wait until the next scheduled run.
- A GitHub Actions manual run is also available from the Actions tab.

The repository workflow runs every 15 minutes throughout the day. Scheduled content is generated near its configured Asia/Tashkent slot; queued Telegram admin actions are handled on a subsequent run, so approval-button responses may be delayed. GitHub Actions usage is subject to the private repository's included monthly runner-minute quota; monitor the repository's Actions billing/usage page.

## Telegram-only approval

- Every generated draft is sent to the configured Telegram administrator(s).
- Admins review, edit, approve, or reject drafts directly in Telegram.
- Only the inline **Approve & publish** button publishes content to the channel.
- Rejected and pending drafts are never published.
- The optional web dashboard is monitoring-only and has no approval, edit, reject, or publish controls.
- The bot must be an administrator in the channel with permission to post.

## Content workflow

- Five daily content drafts at 08:00, 11:00, 14:00, 17:00, and 20:30 Asia/Tashkent: C1 Vocabulary, Grammar Quiz, Reading Practice, Speaking Tips, and an APTIS-style Mock Test.
- Scheduled posts are published automatically to @educationmarkazi; the main channel @APTIS_FOR_TEACHERSS is not targeted.
- Neon runtime keys prevent the same scheduled slot from generating duplicate drafts on later workflow runs.
- Original Aptis-style practice material for Reading, Writing, Speaking, Grammar, Vocabulary, and Listening.
- Listening mock creation accepts an MP3, embeds it into a standalone HTML file, and sends that file to the Telegram admin for review.
- Content must not be described as official, reproduced, leaked, or guaranteed exam content.

## AI provider: Google Gemini

The bot uses Google's official Google Gen AI Python SDK and Gemini Developer API.

1. Create an API key in [Google AI Studio](https://aistudio.google.com/apikey).
2. Add it as the GitHub Actions secret `GEMINI_API_KEY`.
3. The default model is `gemini-3.8-flash`; override it with the Actions variable `GEMINI_MODEL` if required.
4. Free-tier access and quotas depend on the model and Google account. Check current limits before relying on automated generation.

## Neon PostgreSQL

A dedicated Neon project stores the bot's data. It is separate from Aptis Master and Teacher Hasan databases.

Add the Neon connection string as the GitHub Actions secret `DATABASE_URL`. Use the direct connection string; the app enables TLS. Do not commit connection strings or paste credentials into chat.

## GitHub Actions configuration

In repository **Settings → Secrets and variables → Actions**, add these secrets:

- `TELEGRAM_BOT_TOKEN`: token from @BotFather.
- `ADMIN_USER_IDS`: comma-separated numeric Telegram user IDs.
- `GEMINI_API_KEY`: Google AI Studio API key.
- `DATABASE_URL`: Neon PostgreSQL connection string.

Add these variables:

- Scheduled workflow currently sets `CHANNEL_ID` directly to `@educationmarkazi` for testing. Change it only after explicitly deciding to move to the main channel.
- `GEMINI_MODEL`: `gemini-3.8-flash` (optional; this is already the application default).

The workflow is `.github/workflows/bot-scheduler.yml`. GitHub only activates scheduled workflows from the repository's default branch. This feature branch is still in Draft PR #1, so scheduled execution will not start until you explicitly approve merging it into `main`. After the merge, it can be started manually from **Actions → APTIS Content Bot — scheduled runner → Run workflow**.

## Local setup

1. Create a Telegram bot with [@BotFather](https://t.me/BotFather).
2. Add the bot to the target channel as an administrator with permission to post.
3. Copy `.env.example` to `.env` and set the required variables.
4. Install Python 3.11+ and dependencies: `pip install -r requirements.txt`.
5. Run: `python -m app`.

## Telegram commands

- `/start`
- `/draft vocabulary|reading|writing|speaking|grammar|vocabulary_mock`
- `/mock reading|writing|speaking|grammar|vocabulary|listening`
- `/pending`
- `/review DRAFT_ID`

## Security and readiness

- Only IDs in `ADMIN_USER_IDS` can manage drafts.
- Keep all tokens, API keys, and the database connection string in GitHub Actions secrets.
- Scheduled publishing is automatic to the test channel; manual drafts still require Telegram approval.
- The initial live test must verify Telegram update processing, Gemini generation, review/edit/approve/reject, channel publication, and persistence across separate workflow runs.
- No Render deployment is required. Do not use the existing Aptis Master or Teacher Hasan database projects for this bot.
