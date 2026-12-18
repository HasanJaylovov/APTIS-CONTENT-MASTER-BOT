import uuid
from io import BytesIO
from datetime import datetime
from zoneinfo import ZoneInfo

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, BufferedInputFile

from app.config import settings
from app.database import (
    init_db, close_db, create_draft, get_draft, update_draft, set_draft_status,
    get_setting, set_setting, list_pending_drafts, get_runtime, set_runtime,
)
from app.generator import generate_draft, generate_mock_html
from app.mock_builder import attach_listening_audio
from app.telegram_publisher import PartialTelegramPublishError, publish_quiz_post
from app.storage import PostgresStorage

dp = Dispatcher(storage=PostgresStorage())

class DraftEdit(StatesGroup):
    waiting_for_content = State()

class ListeningUpload(StatesGroup):
    waiting_for_audio = State()

def is_admin(user_id: int) -> bool:
    return user_id in settings.admins

def review_keyboard(draft_id: str, editable: bool = True) -> InlineKeyboardMarkup:
    rows = [[
        InlineKeyboardButton(text="✅ Approve & publish", callback_data=f"approve:{draft_id}"),
        InlineKeyboardButton(text="🗑 Reject", callback_data=f"reject:{draft_id}"),
    ]]
    if editable:
        rows.append([InlineKeyboardButton(text="✏️ Edit draft", callback_data=f"edit:{draft_id}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)

async def send_long_message(bot: Bot, chat_id: int | str, content: str) -> None:
    for chunk_start in range(0, max(len(content), 1), 3900):
        await bot.send_message(chat_id=chat_id, text=content[chunk_start:chunk_start + 3900])

DEFAULT_DAILY_CONTENT_SCHEDULE = [
    ("08:00", "vocabulary", "C1 Vocabulary"),
    ("11:00", "grammar", "Grammar Quiz"),
    ("14:00", "reading", "Reading Practice"),
    ("17:00", "speaking", "Speaking Tips"),
    ("20:30", "vocabulary_mock", "APTIS Mock Test"),
]


async def create_and_notify_scheduled_content(bot: Bot, kind: str, label: str) -> None:
    content = await generate_draft(kind)
    draft_id = uuid.uuid4().hex[:12]
    await create_draft(draft_id, kind, content)
    if not await set_draft_status(draft_id, "pending", "publishing"):
        raise RuntimeError(f"Could not lock scheduled draft {draft_id} for publishing.")

    try:
        if kind in {"vocabulary", "reading", "grammar", "vocabulary_mock"}:
            quiz_count = await publish_quiz_post(bot, settings.channel_id, content)
            publish_summary = f"Post + {quiz_count} Telegram quiz questions"
        else:
            await send_long_message(bot, settings.channel_id, content)
            publish_summary = "Text post"
        await set_draft_status(draft_id, "publishing", "published")
    except PartialTelegramPublishError as exc:
        await set_draft_status(draft_id, "publishing", "partial")
        for admin_id in settings.admins:
            try:
                await bot.send_message(
                    admin_id,
                    f"⚠️ PARTIAL AUTO-PUBLISH — {label.upper()}\nDraft: {draft_id}\n"
                    f"{exc.sent_count} Telegram message(s) were sent before an error. "
                    "The draft is locked to prevent duplicate retries. Check the test channel.",
                )
            except Exception:
                pass
        raise
    except Exception:
        await set_draft_status(draft_id, "publishing", "failed")
        raise

    preview = content if len(content) <= 2500 else content[:2500] + "\n\n[Preview shortened.]"
    for admin_id in settings.admins:
        try:
            await bot.send_message(
                admin_id,
                f"✅ AUTO-PUBLISHED — {label.upper()}\nDraft: {draft_id}\n"
                f"Channel: {settings.channel_id}\nResult: {publish_summary}\n\n{preview}",
            )
        except Exception:
            # Channel publication is already complete; an admin-notification
            # failure must not cause the scheduled slot to be published twice.
            pass

@dp.message(Command("start"))
async def start(message: Message, state: FSMContext):
    await state.clear()
    if not message.from_user or not is_admin(message.from_user.id):
        await message.answer("APTIS Content Master Bot. Draft review is restricted to administrators.")
        return
    await message.answer(
        "APTIS Content Master Bot is ready.\n\n"
        "Draft commands:\n/draft vocabulary\n/draft reading\n/draft writing\n"
        "/draft speaking\n/draft grammar\n/draft vocabulary_mock\n/mock reading\n/mock writing\n/mock speaking\n/mock grammar\n/mock vocabulary\n/mock listening (then upload the MP3)\n/pending\n/review DRAFT_ID\n\n"
        "Daily SMM schedule (automatic):\n"
        "08:00 Vocabulary • 11:00 Grammar • 14:00 Reading\n"
        "17:00 Speaking • 20:30 APTIS Mock Test\n"
        f"Timezone: {settings.timezone}. Scheduled posts publish automatically to {settings.channel_id}; manual drafts still require approval."
    )

@dp.message(Command("pending"))
async def list_pending_handler(message: Message):
    if not message.from_user or not is_admin(message.from_user.id):
        return
    drafts = await list_pending_drafts()
    if not drafts:
        await message.answer("There are no pending drafts.")
        return
    lines = ["🗂 PENDING DRAFTS"]
    for item in drafts:
        lines.append(f"• {item['id']} — {item['kind']} — {item['created_at'][:16]}")
    lines.append("\nUse /review DRAFT_ID to reopen a draft for review.")
    await message.answer("\n".join(lines))

@dp.message(Command("review"))
async def review_existing_handler(message: Message):
    if not message.from_user or not is_admin(message.from_user.id):
        return
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) != 2:
        await message.answer("Use: /review DRAFT_ID")
        return
    draft_id = parts[1].strip()
    draft = await get_draft(draft_id)
    if not draft or draft["status"] != "pending":
        await message.answer("Pending draft not found.")
        return
    if draft["kind"].startswith("mock_"):
        mock_type = draft["kind"].removeprefix("mock_")
        file = BufferedInputFile(draft["content"].encode("utf-8"), filename=f"aptis_{mock_type}_mock.html")
        await message.answer_document(
            document=file,
            caption=f"🧩 PENDING MOCK — {mock_type.upper()}\nID: {draft_id}",
            reply_markup=review_keyboard(draft_id, editable=False),
        )
    else:
        preview = draft["content"] if len(draft["content"]) <= 3300 else draft["content"][:3300] + "\n\n[Preview shortened.]"
        await message.answer(
            f"📝 PENDING DRAFT — {draft['kind'].upper()}\nID: {draft_id}\n\n{preview}",
            reply_markup=review_keyboard(draft_id),
        )

@dp.message(Command("draft"))
async def create_draft_handler(message: Message):
    if not message.from_user or not is_admin(message.from_user.id):
        return
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) != 2:
        await message.answer("Use: /draft vocabulary|reading|writing|speaking|grammar|vocabulary_mock")
        return
    kind = parts[1].strip().lower()
    status = await message.answer("⏳ Generating a draft for your review…")
    try:
        content = await generate_draft(kind)
        draft_id = uuid.uuid4().hex[:12]
        await create_draft(draft_id, kind, content)
        preview = content if len(content) <= 3300 else content[:3300] + "\n\n[Preview shortened; full draft will be published.]"
        await message.answer(
            f"📝 DRAFT — {kind.upper()}\nID: {draft_id}\n\n{preview}\n\n"
            "Nothing is published until you approve it.",
            reply_markup=review_keyboard(draft_id),
        )
        await status.delete()
    except Exception as exc:
        await status.edit_text(f"Draft generation failed: {type(exc).__name__}: {exc}")

@dp.message(Command("mock"))
async def create_mock_handler(message: Message, state: FSMContext):
    if not message.from_user or not is_admin(message.from_user.id):
        return
    parts = (message.text or "").split(maxsplit=1)
    supported = {"reading", "writing", "speaking", "grammar", "vocabulary", "listening"}
    if len(parts) != 2 or parts[1].strip().lower() not in supported:
        await message.answer("Use: /mock reading | writing | speaking | grammar | vocabulary | listening")
        return
    kind = parts[1].strip().lower()
    status = await message.answer("⏳ Building your interactive HTML mock…")
    try:
        html_content = await generate_mock_html(kind)
        if kind == "listening":
            await state.set_state(ListeningUpload.waiting_for_audio)
            await state.update_data(html_content=html_content)
            await status.delete()
            await message.answer(
                "🎧 Listening questions are ready (17 questions). Now upload the matching MP3 "
                "as an audio file or document. The MP3 will be embedded inside the HTML, so "
                "students will not need an external audio link. Maximum file size: 14 MB. "
                "Use /cancel to stop."
            )
            return
        draft_id = uuid.uuid4().hex[:12]
        await create_draft(draft_id, f"mock_{kind}", html_content)
        file = BufferedInputFile(
            html_content.encode("utf-8"),
            filename=f"aptis_{kind}_mock.html",
        )
        await message.answer_document(
            document=file,
            caption=(
                f"🧩 ADMIN PREVIEW — {kind.upper()}\n"
                f"Draft ID: {draft_id}\n"
                "Download and open this HTML file to inspect the complete mock. "
                "It will reach the channel only after you approve it."
            ),
            reply_markup=review_keyboard(draft_id, editable=False),
        )
        await status.delete()
    except Exception as exc:
        await status.edit_text(f"Mock generation failed: {type(exc).__name__}: {exc}")

@dp.message(Command("cancel"), ListeningUpload.waiting_for_audio)
async def cancel_listening_upload(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Listening mock creation cancelled. No draft was saved.")

@dp.message(ListeningUpload.waiting_for_audio)
async def receive_listening_audio(message: Message, bot: Bot, state: FSMContext):
    if not message.from_user or not is_admin(message.from_user.id):
        await state.clear()
        return

    media = message.audio or message.document
    if not media:
        await message.answer("Please upload the matching MP3 as an audio file or document, or use /cancel.")
        return
    file_name = (getattr(media, "file_name", None) or "").lower()
    mime_type = getattr(media, "mime_type", None)
    if not (file_name.endswith(".mp3") or mime_type == "audio/mpeg"):
        await message.answer("Only MP3 audio is accepted for this Listening mock. Please upload a .mp3 file.")
        return
    if mime_type not in (None, "audio/mpeg", "application/octet-stream"):
        await message.answer("The file must be an MP3 audio file (audio/mpeg).")
        return
    if media.file_size and media.file_size > 14 * 1024 * 1024:
        await message.answer("The MP3 is larger than 14 MB. Compress it and upload it again.")
        return

    status = await message.answer("⏳ Embedding MP3 audio into the self-contained HTML mock…")
    try:
        data = await state.get_data()
        html_content = data.get("html_content")
        if not html_content:
            await state.clear()
            await status.edit_text("Listening draft session expired. Please run /mock listening again.")
            return
        telegram_file = await bot.get_file(media.file_id)
        if not telegram_file.file_path:
            raise RuntimeError("Telegram did not return a downloadable file path.")
        audio_buffer = BytesIO()
        await bot.download_file(telegram_file.file_path, destination=audio_buffer)
        audio_bytes = audio_buffer.getvalue()
        if len(audio_bytes) > 14 * 1024 * 1024:
            raise RuntimeError("The downloaded MP3 exceeds the 14 MB limit.")
        html_content = attach_listening_audio(html_content, audio_bytes, "audio/mpeg")

        draft_id = uuid.uuid4().hex[:12]
        await create_draft(draft_id, "mock_listening", html_content)
        html_file = BufferedInputFile(
            html_content.encode("utf-8"),
            filename="aptis_listening_mock.html",
        )
        await message.answer_document(
            document=html_file,
            caption=(
                "🧩 ADMIN PREVIEW — LISTENING\n"
                f"Draft ID: {draft_id}\n"
                "The MP3 is embedded in this HTML file. Download and open it to test audio, "
                "questions, timer and answer checking. It will be published only after approval."
            ),
            reply_markup=review_keyboard(draft_id, editable=False),
        )
        await state.clear()
        await status.delete()
    except Exception as exc:
        await status.edit_text(f"Listening mock build failed: {type(exc).__name__}: {exc}")

@dp.callback_query(F.data.startswith("edit:"))
async def begin_edit(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or not is_admin(callback.from_user.id):
        await callback.answer("Not authorized.", show_alert=True)
        return
    draft_id = callback.data.split(":", 1)[1]
    draft = await get_draft(draft_id)
    if not draft or draft["status"] != "pending":
        await callback.answer("Pending draft not found.", show_alert=True)
        return
    await state.set_state(DraftEdit.waiting_for_content)
    await state.update_data(draft_id=draft_id)
    await callback.message.answer(
        f"Send the complete replacement text for draft {draft_id} in your next message. Use /cancel to stop editing."
    )
    await callback.answer()

@dp.message(Command("cancel"), DraftEdit.waiting_for_content)
async def cancel_edit(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Editing cancelled.")

@dp.message(DraftEdit.waiting_for_content)
async def save_edit(message: Message, state: FSMContext):
    if not message.from_user or not is_admin(message.from_user.id):
        await state.clear()
        return
    content = (message.text or message.caption or "").strip()
    if not content:
        await message.answer("Please send the replacement as text.")
        return
    data = await state.get_data()
    draft_id = data.get("draft_id")
    if not draft_id or not await update_draft(draft_id, content):
        await state.clear()
        await message.answer("Draft could not be updated; it may no longer be pending.")
        return
    await state.clear()
    draft = await get_draft(draft_id)
    preview = content if len(content) <= 3300 else content[:3300] + "\n\n[Preview shortened.]"
    await message.answer(
        f"✏️ UPDATED DRAFT — {draft['kind'].upper()}\nID: {draft_id}\n\n{preview}",
        reply_markup=review_keyboard(draft_id),
    )

@dp.callback_query(F.data.startswith("approve:"))
async def approve_draft(callback: CallbackQuery, bot: Bot):
    if not callback.from_user or not is_admin(callback.from_user.id):
        await callback.answer("Not authorized.", show_alert=True)
        return
    draft_id = callback.data.split(":", 1)[1]
    draft = await get_draft(draft_id)
    if not draft or draft["status"] != "pending":
        await callback.answer("Draft not found or already processed.", show_alert=True)
        return
    if not await set_draft_status(draft_id, "pending", "publishing"):
        await callback.answer("This draft is already being processed.", show_alert=True)
        return
    try:
        if draft["kind"].startswith("mock_"):
            mock_type = draft["kind"].removeprefix("mock_")
            file = BufferedInputFile(draft["content"].encode("utf-8"), filename=f"aptis_{mock_type}_mock.html")
            await bot.send_document(
                chat_id=settings.channel_id,
                document=file,
                caption=f"APTIS-STYLE {mock_type.upper()} PRACTICE MOCK\nOriginal learning material • Aptis Master × APTIS_FOR_TEACHERSS",
            )
        elif draft["kind"] in {"vocabulary", "reading", "grammar", "vocabulary_mock"}:
            quiz_count = await publish_quiz_post(bot, settings.channel_id, draft["content"])
            await set_draft_status(draft_id, "publishing", "published")
            await callback.message.edit_reply_markup(reply_markup=None)
            await callback.answer(f"Published the post and {quiz_count} Telegram quiz questions.")
            return
        else:
            await send_long_message(bot, settings.channel_id, draft["content"])
        await set_draft_status(draft_id, "publishing", "published")
        await callback.message.edit_reply_markup(reply_markup=None)
        await callback.answer("Published to the channel.")
    except PartialTelegramPublishError as exc:
        # Some channel messages are already live. Do not return this draft to
        # pending, otherwise a second approval would duplicate those messages.
        await set_draft_status(draft_id, "publishing", "partial")
        await callback.message.edit_reply_markup(reply_markup=None)
        await callback.message.answer(
            f"⚠️ PARTIAL PUBLISH — draft {draft_id}\n"
            f"{exc.sent_count} Telegram message(s) were sent before the failure. "
            "The draft has been locked to prevent duplicate posts. Check the channel "
            "before deciding whether to publish the remaining questions manually."
        )
        await callback.answer("Partial publish; duplicate retry blocked.", show_alert=True)
    except Exception as exc:
        await set_draft_status(draft_id, "publishing", "pending")
        await callback.answer(f"Publish failed: {type(exc).__name__}", show_alert=True)

@dp.callback_query(F.data.startswith("reject:"))
async def reject_draft(callback: CallbackQuery):
    if not callback.from_user or not is_admin(callback.from_user.id):
        await callback.answer("Not authorized.", show_alert=True)
        return
    draft_id = callback.data.split(":", 1)[1]
    if not await set_draft_status(draft_id, "pending", "rejected"):
        await callback.answer("Draft not found or already processed.", show_alert=True)
        return
    await callback.message.edit_reply_markup(reply_markup=None)
    await callback.answer("Draft rejected.")

async def _run_due_content_jobs(bot: Bot) -> None:
    now = datetime.now(ZoneInfo(settings.timezone))
    today = now.date().isoformat()

    # GitHub Actions runs every 15 minutes. A 60-minute grace window
    # tolerates delayed runners; the Neon runtime key prevents duplicates.
    for value, kind, label in DEFAULT_DAILY_CONTENT_SCHEDULE:
        try:
            hour, minute = map(int, value.split(":"))
            scheduled = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        except (ValueError, TypeError):
            continue

        age_seconds = (now - scheduled).total_seconds()
        if 0 <= age_seconds <= 60 * 60:
            key = f"daily_content:{today}:{value}:{kind}"
            if await get_runtime(key):
                continue
            await create_and_notify_scheduled_content(bot, kind, label)
            await set_runtime(key, "done")


async def run():
    await init_db()
    bot = Bot(token=settings.telegram_bot_token)
    try:
        # Each GitHub Actions run handles queued Telegram updates once, then exits.
        await bot.delete_webhook(drop_pending_updates=False)
        offset_value = await get_runtime("telegram_update_offset")
        offset = int(offset_value) if offset_value else None
        updates = await bot.get_updates(
            offset=(offset + 1) if offset is not None else None,
            timeout=0,
            allowed_updates=dp.resolve_used_update_types(),
        )
        for update in updates:
            await dp.feed_update(bot, update)
            offset = update.update_id
            await set_runtime("telegram_update_offset", str(offset))

        await _run_due_content_jobs(bot)
    finally:
        await bot.session.close()
        await close_db()
