from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties

from app.config import settings
from app.generator import generate_draft

dp = Dispatcher()
# In-memory draft store is sufficient for the first local smoke test.
# Persistent storage will be added before production deployment.
drafts: dict[str, str] = {}

def is_admin(user_id: int) -> bool:
    return user_id in settings.admins

def review_keyboard(draft_id: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="✅ Approve & publish", callback_data=f"approve:{draft_id}"),
        InlineKeyboardButton(text="🗑 Reject", callback_data=f"reject:{draft_id}"),
    ]])

@dp.message(Command("start"))
async def start(message: Message):
    if not message.from_user or not is_admin(message.from_user.id):
        await message.answer("APTIS Content Master Bot. Draft review is restricted to administrators.")
        return
    await message.answer(
        "APTIS Content Master Bot is ready.\n\n"
        "Commands:\n"
        "/draft vocabulary — 6 C1 words + quiz\n"
        "/draft reading\n/draft writing\n/draft speaking\n"
        "/draft grammar\n/draft vocabulary_mock"
    )

@dp.message(Command("draft"))
async def create_draft(message: Message):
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
        draft_id = str(status.message_id)
        drafts[draft_id] = content
        # Send as plain text to avoid model-generated HTML breaking Telegram markup.
        await message.answer(
            f"📝 DRAFT — {kind.upper()}\n\n{content}\n\n"
            "Nothing is published until you approve it.",
            reply_markup=review_keyboard(draft_id),
        )
        await status.delete()
    except Exception as exc:
        await status.edit_text(f"Draft generation failed: {type(exc).__name__}: {exc}")

@dp.callback_query(F.data.startswith("approve:"))
async def approve_draft(callback: CallbackQuery, bot: Bot):
    if not callback.from_user or not is_admin(callback.from_user.id):
        await callback.answer("Not authorized.", show_alert=True)
        return
    draft_id = callback.data.split(":", 1)[1]
    content = drafts.get(draft_id)
    if not content:
        await callback.answer("Draft not found; it may have expired.", show_alert=True)
        return
    try:
        await bot.send_message(chat_id=settings.channel_id, text=content)
        drafts.pop(draft_id, None)
        await callback.message.edit_reply_markup(reply_markup=None)
        await callback.answer("Published to the channel.")
    except Exception as exc:
        await callback.answer(f"Publish failed: {type(exc).__name__}", show_alert=True)

@dp.callback_query(F.data.startswith("reject:"))
async def reject_draft(callback: CallbackQuery):
    if not callback.from_user or not is_admin(callback.from_user.id):
        await callback.answer("Not authorized.", show_alert=True)
        return
    draft_id = callback.data.split(":", 1)[1]
    drafts.pop(draft_id, None)
    await callback.message.edit_reply_markup(reply_markup=None)
    await callback.answer("Draft rejected.")

async def run():
    bot = Bot(
        token=settings.telegram_bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    await dp.start_polling(bot)
