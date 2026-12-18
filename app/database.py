import json
from datetime import datetime, timezone
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

import asyncpg

from app.config import settings

_pool: asyncpg.Pool | None = None


def _clean_dsn(value: str) -> str:
    parsed = urlsplit(value)
    query = [(key, val) for key, val in parse_qsl(parsed.query, keep_blank_values=True)
             if key not in {"sslmode", "channel_binding"}]
    return urlunsplit((parsed.scheme, parsed.netloc, parsed.path, urlencode(query), parsed.fragment))


async def init_db() -> None:
    global _pool
    if _pool is not None:
        return
    if not settings.database_url:
        raise RuntimeError("DATABASE_URL is missing. Add the Neon PostgreSQL connection string.")
    _pool = await asyncpg.create_pool(
        dsn=_clean_dsn(settings.database_url),
        ssl="require",
        min_size=1,
        max_size=3,
        command_timeout=30,
    )
    async with _pool.acquire() as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS drafts (
                id TEXT PRIMARY KEY,
                kind TEXT NOT NULL,
                content TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
        """)
        await db.execute("CREATE INDEX IF NOT EXISTS idx_drafts_status_created ON drafts(status, created_at DESC)")
        await db.execute("""
            CREATE TABLE IF NOT EXISTS bot_settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS bot_runtime (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS bot_fsm (
                storage_key TEXT PRIMARY KEY,
                state TEXT,
                data JSONB NOT NULL DEFAULT '{}'::jsonb,
                updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
        """)


def _db() -> asyncpg.Pool:
    if _pool is None:
        raise RuntimeError("Database is not initialized. Call init_db() first.")
    return _pool


def _iso(value):
    return value.isoformat() if isinstance(value, datetime) else value


async def create_draft(draft_id: str, kind: str, content: str) -> None:
    async with _db().acquire() as db:
        await db.execute(
            "INSERT INTO drafts(id, kind, content, status) VALUES($1, $2, $3, 'pending')",
            draft_id, kind, content,
        )


async def get_draft(draft_id: str):
    async with _db().acquire() as db:
        row = await db.fetchrow(
            "SELECT id, kind, content, status, created_at, updated_at FROM drafts WHERE id = $1",
            draft_id,
        )
    if not row:
        return None
    result = dict(row)
    result["created_at"] = _iso(result.get("created_at"))
    result["updated_at"] = _iso(result.get("updated_at"))
    return result


async def update_draft(draft_id: str, content: str) -> bool:
    async with _db().acquire() as db:
        result = await db.execute(
            "UPDATE drafts SET content = $1, updated_at = NOW() WHERE id = $2 AND status = 'pending'",
            content, draft_id,
        )
    return result.endswith(" 1")


async def set_draft_status(draft_id: str, old_status: str, new_status: str) -> bool:
    async with _db().acquire() as db:
        result = await db.execute(
            "UPDATE drafts SET status = $1, updated_at = NOW() WHERE id = $2 AND status = $3",
            new_status, draft_id, old_status,
        )
    return result.endswith(" 1")


async def get_setting(key: str) -> str | None:
    async with _db().acquire() as db:
        return await db.fetchval("SELECT value FROM bot_settings WHERE key = $1", key)


async def set_setting(key: str, value: str) -> None:
    async with _db().acquire() as db:
        await db.execute("""
            INSERT INTO bot_settings(key, value, updated_at) VALUES($1, $2, NOW())
            ON CONFLICT(key) DO UPDATE SET value = EXCLUDED.value, updated_at = NOW()
        """, key, value)


async def list_pending_drafts(limit: int = 20):
    async with _db().acquire() as db:
        rows = await db.fetch(
            "SELECT id, kind, created_at FROM drafts WHERE status = 'pending' ORDER BY created_at DESC LIMIT $1",
            limit,
        )
    return [{**dict(row), "created_at": _iso(row["created_at"])} for row in rows]


async def list_drafts(status: str | None = None, limit: int = 100):
    async with _db().acquire() as db:
        if status:
            rows = await db.fetch(
                "SELECT id, kind, content, status, created_at, updated_at FROM drafts WHERE status = $1 ORDER BY created_at DESC LIMIT $2",
                status, limit,
            )
        else:
            rows = await db.fetch(
                "SELECT id, kind, content, status, created_at, updated_at FROM drafts ORDER BY created_at DESC LIMIT $1",
                limit,
            )
    result = []
    for row in rows:
        item = dict(row)
        item["created_at"] = _iso(item.get("created_at"))
        item["updated_at"] = _iso(item.get("updated_at"))
        result.append(item)
    return result


async def get_runtime(key: str) -> str | None:
    async with _db().acquire() as db:
        return await db.fetchval("SELECT value FROM bot_runtime WHERE key = $1", key)


async def set_runtime(key: str, value: str) -> None:
    async with _db().acquire() as db:
        await db.execute("""
            INSERT INTO bot_runtime(key, value, updated_at) VALUES($1, $2, NOW())
            ON CONFLICT(key) DO UPDATE SET value = EXCLUDED.value, updated_at = NOW()
        """, key, value)


async def get_fsm_record(storage_key: str):
    async with _db().acquire() as db:
        row = await db.fetchrow(
            "SELECT state, data FROM bot_fsm WHERE storage_key = $1",
            storage_key,
        )
    if not row:
        return None
    data = row["data"]
    if isinstance(data, str):
        data = json.loads(data)
    return {"state": row["state"], "data": data or {}}


async def save_fsm_record(storage_key: str, state: str | None, data: dict) -> None:
    async with _db().acquire() as db:
        await db.execute("""
            INSERT INTO bot_fsm(storage_key, state, data, updated_at)
            VALUES($1, $2, $3::jsonb, NOW())
            ON CONFLICT(storage_key) DO UPDATE
            SET state = EXCLUDED.state, data = EXCLUDED.data, updated_at = NOW()
        """, storage_key, state, json.dumps(data, ensure_ascii=False))


async def delete_fsm_record(storage_key: str) -> None:
    async with _db().acquire() as db:
        await db.execute("DELETE FROM bot_fsm WHERE storage_key = $1", storage_key)


async def close_db() -> None:
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None
