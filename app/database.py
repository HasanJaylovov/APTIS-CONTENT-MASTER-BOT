import aiosqlite
from datetime import datetime, timezone
from pathlib import Path

from app.config import settings

DB_PATH = Path(settings.database_path)

async def init_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS drafts (
                id TEXT PRIMARY KEY, kind TEXT NOT NULL, content TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT NOT NULL, updated_at TEXT NOT NULL
            )
        """)
        await db.execute("CREATE INDEX IF NOT EXISTS idx_drafts_status ON drafts(status)")
        await db.execute("""
            CREATE TABLE IF NOT EXISTS bot_settings (
                key TEXT PRIMARY KEY, value TEXT NOT NULL, updated_at TEXT NOT NULL
            )
        """)
        await db.commit()

async def create_draft(draft_id: str, kind: str, content: str) -> None:
    now = datetime.now(timezone.utc).isoformat()
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO drafts(id, kind, content, status, created_at, updated_at) VALUES (?, ?, ?, 'pending', ?, ?)",
            (draft_id, kind, content, now, now),
        )
        await db.commit()

async def get_draft(draft_id: str):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute("SELECT id, kind, content, status FROM drafts WHERE id = ?", (draft_id,))
        row = await cursor.fetchone()
        return dict(row) if row else None

async def update_draft(draft_id: str, content: str) -> bool:
    now = datetime.now(timezone.utc).isoformat()
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "UPDATE drafts SET content = ?, updated_at = ? WHERE id = ? AND status = 'pending'",
            (content, now, draft_id),
        )
        await db.commit()
        return cursor.rowcount == 1

async def set_draft_status(draft_id: str, old_status: str, new_status: str) -> bool:
    now = datetime.now(timezone.utc).isoformat()
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "UPDATE drafts SET status = ?, updated_at = ? WHERE id = ? AND status = ?",
            (new_status, now, draft_id, old_status),
        )
        await db.commit()
        return cursor.rowcount == 1

async def get_setting(key: str) -> str | None:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("SELECT value FROM bot_settings WHERE key = ?", (key,))
        row = await cursor.fetchone()
        return row[0] if row else None

async def set_setting(key: str, value: str) -> None:
    now = datetime.now(timezone.utc).isoformat()
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO bot_settings(key, value, updated_at) VALUES (?, ?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at",
            (key, value, now),
        )
        await db.commit()

async def list_pending_drafts(limit: int = 20):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            "SELECT id, kind, created_at FROM drafts WHERE status = 'pending' "
            "ORDER BY created_at DESC LIMIT ?",
            (limit,),
        )
        return [dict(row) for row in await cursor.fetchall()]


async def list_drafts(status: str | None = None, limit: int = 100):
    """Return recent drafts for the authenticated admin dashboard."""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        if status:
            cursor = await db.execute(
                "SELECT id, kind, content, status, created_at, updated_at FROM drafts "
                "WHERE status = ? ORDER BY created_at DESC LIMIT ?",
                (status, limit),
            )
        else:
            cursor = await db.execute(
                "SELECT id, kind, content, status, created_at, updated_at FROM drafts "
                "ORDER BY created_at DESC LIMIT ?",
                (limit,),
            )
        return [dict(row) for row in await cursor.fetchall()]
