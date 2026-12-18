# APTIS Content Master Bot

Production-oriented Telegram content workflow for **APTIS_FOR_TEACHERSS** and Aptis-style learning materials.

## Telegram-first approval

- Every generated draft is stored in SQLite and sent to configured Telegram administrator(s).
- Admins review, edit, approve, or reject drafts directly in Telegram.
- Approval is performed only with the Telegram inline **Approve & publish** button.
- Rejected and pending drafts are never published.
- The optional web dashboard is monitoring-only: it shows content history and schedule settings. It does not approve, edit, reject, or publish content.
- Channel publishing requires the bot to be an administrator in the target channel with permission to post.

## Content workflow

- Two daily C1 vocabulary drafts, each containing six items (12 vocabulary items per day).
- Original Aptis-style practice material for Reading, Writing, Speaking, Grammar, Vocabulary, and Listening.
- Listening mock creation accepts an MP3, embeds it into a standalone HTML file, and sends that file to the Telegram admin for review.
- Content must not be described as official, reproduced, leaked, or guaranteed exam content.

## AI provider: Google Gemini

The bot uses Google's official **Google Gen AI Python SDK** and Gemini Developer API.

1. Create an API key in [Google AI Studio](https://aistudio.google.com/apikey).
2. Set `GEMINI_API_KEY` as an environment secret.
3. The default model is `gemini-3.8-flash`; it can be changed with `GEMINI_MODEL`.
4. Review current quotas and pricing in Google AI Studio before production use. Free-tier availability and limits depend on the model and account; usage is not unlimited.

Mock generation requests JSON output from Gemini and validates the returned structure before building the HTML exam. Invalid JSON is retried once. A valid API key and available model quota are required for generation.

## Local setup

1. Create a Telegram bot with [@BotFather](https://t.me/BotFather).
2. Add the bot to the target channel as an administrator with permission to post.
3. Copy `.env.example` to `.env` and set all required variables.
4. Install Python 3.11+ and dependencies: `pip install -r requirements.txt`.
5. Run: `python -m app`.

## Required environment variables

- `TELEGRAM_BOT_TOKEN`: BotFather token. Keep it secret; never commit it.
- `ADMIN_USER_IDS`: comma-separated numeric Telegram user IDs allowed to review drafts.
- `CHANNEL_ID`: target channel username (for example `@APTIS_FOR_TEACHERSS`) or numeric chat ID.
- `GEMINI_API_KEY`: Gemini API key from Google AI Studio.
- `GEMINI_MODEL`: Gemini model ID; defaults to `gemini-3.8-flash`.
- `TIMEZONE`: defaults to `Asia/Tashkent`.
- `DATABASE_PATH`: defaults to `data/aptis_content_bot.sqlite3`.

## Render production deployment

The repository includes `render.yaml` for a persistent Python Background Worker in Oregon.

1. Connect the GitHub repository to Render and create a Blueprint using `render.yaml` on branch `feature/persistent-review-workflow`.
2. Review the proposed worker and persistent disk plan before applying it. The worker uses the Starter plan; Render charges according to the current workspace pricing.
3. Set `TELEGRAM_BOT_TOKEN`, `ADMIN_USER_IDS`, and `GEMINI_API_KEY` as secret environment variables in Render. Do not paste secrets into GitHub or chat.
4. Confirm `CHANNEL_ID` is the intended channel and that the bot has channel-posting permission.
5. Deploy and inspect worker logs. The bot should report successful Telegram polling; test draft generation and approval with an admin account before announcing production readiness.

The worker mounts a 1 GB persistent disk at `/var/data` and stores SQLite at `/var/data/aptis_content_bot.sqlite3`, so drafts and schedule settings survive worker restarts and deploys.

## Scheduling

Use `/schedule HH:MM HH:MM` in Telegram to configure two daily vocabulary draft times (Tashkent time), or `/schedule_off` to disable them. Scheduled drafts are sent to admins and are never auto-published.

## Admin commands

- `/start`
- `/draft vocabulary|reading|writing|speaking|grammar|vocabulary_mock`
- `/mock reading|writing|speaking|grammar|vocabulary|listening`
- `/pending`
- `/review DRAFT_ID`
- `/schedule HH:MM HH:MM`
- `/schedule_off`

## Security and operational notes

- Only Telegram IDs listed in `ADMIN_USER_IDS` can manage drafts.
- Keep the Telegram bot token and Gemini API key in Render secret environment variables.
- Never publish content without an explicit Telegram admin approval.
- SQLite requires the persistent disk to remain attached to this single worker instance.
- The first production deployment is not considered verified until Telegram polling, Gemini generation, draft review, publication, and restart persistence have all been tested.
