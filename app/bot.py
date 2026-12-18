import uuid

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton

from app.config import settings
from app.database import init_db, create_draft, get_draft, update_draft, set_draft_status
from app.generator import generate_draft

dp = Dispatcher()

class DraftEdit(StatesGroup):
    waiting_for_content = State()

def is_admin(user_id: int) -> bool:
    return user_id in settings.admins

def review_keyboard(draft_id: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Approve & publish", callback_data=f"approve:{draft_id}"),
            InlineKeyboardButton(text="🗑 Reject", callback_data=f"reject:{draft_id}"),
        ],
        [InlineKeyboardButton(text="✏️ Edit draft", callback_data=f"edit:{draft_id}")],
    ])

async def send_long_message(bot: Bot, chat_id: int | str, content: str) -> None:
    # Telegram text messages are limited to 4096 characters.
    chunks = [content[i:i + 3900] for i in range(0, len(content), 3900)] or [""]
    for chunk in chunks:
        await bot.send_message(chat_id=chat_id, text=chunk)

@dp.message(Command("start"))
async def start(message: Message, state: FSMContext):
    await state.clear()
    if not message.from_user or not is_admin(message.from_user.id):
        await message.answer("APTIS Content Master Bot. Draft review is restricted to administrators.")
        return
    await message.answer(
        "APTIS Content Master Bot is ready.\\n\\n"
        "Commands:\\n"
        "/draft vocabulary — 6 C1 words + quiz\\n"
        "/draft reading\\n/draft writing\\n/draft speaking\\n"
        "/draft grammar\\n/draft vocabulary_mock\\n\\n"
        "Drafts are stored persistently. Use the Edit button to replace draft text."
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
        preview = content if len(content) <= 3300 else content[:3300] + "\\n\\n[Preview shortened; full draft will be published.]"
        await message.answer(
            f"📝 DRAFT — {kind.upper()}\\nID: {draft_id}\\n\\n{preview}\\n\\n"
            "Nothing is published until you approve it.",
            reply_markup=review_keyboard(draft_id),
        )
        await status.delete()
    except Exception as exc:
        await status.edit_text(f"Draft generation failed: {type(exc).__name__}: {exc}")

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
    preview = content if len(content) <= 3300 else content[:3300] + "\\n\\n[Preview shortened.]"
    await message.answer(
        f"✏️ UPDATED DRAFT — {draft['kind'].upper()}\\nID: {draft_id}\\n\\n{preview}",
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
        await send_long_message(bot, settings.channel_id, draft["content"])
        await set_draft_status(draft_id, "publishing", "published")
        await callback.message.edit_reply_markup(reply_markup=None)
        await callback.answer("Published to the channel.")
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

async def run():
    await init_db()
    bot = Bot(token=settings.telegram_bot_token)
    await dp.start_polling(bot)
