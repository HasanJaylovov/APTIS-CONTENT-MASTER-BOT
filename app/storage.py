import json
from typing import Any

from aiogram.fsm.storage.base import BaseStorage, StorageKey

from app.database import get_fsm_record, save_fsm_record, delete_fsm_record


class PostgresStorage(BaseStorage):
    """Small durable aiogram FSM storage backed by the bot's Neon database."""

    @staticmethod
    def _key(key: StorageKey) -> str:
        values = (
            key.bot_id,
            key.chat_id,
            key.user_id,
            getattr(key, "thread_id", None),
            getattr(key, "business_connection_id", None),
            getattr(key, "destiny", "default"),
        )
        return ":".join("" if value is None else str(value) for value in values)

    async def set_state(self, key: StorageKey, state: Any = None) -> None:
        state_value = state.state if hasattr(state, "state") else state
        current = await get_fsm_record(self._key(key))
        await save_fsm_record(
            self._key(key),
            str(state_value) if state_value is not None else None,
            current.get("data", {}) if current else {},
        )

    async def get_state(self, key: StorageKey) -> str | None:
        current = await get_fsm_record(self._key(key))
        return current.get("state") if current else None

    async def set_data(self, key: StorageKey, data: dict[str, Any]) -> None:
        current = await get_fsm_record(self._key(key))
        await save_fsm_record(
            self._key(key),
            current.get("state") if current else None,
            data,
        )

    async def get_data(self, key: StorageKey) -> dict[str, Any]:
        current = await get_fsm_record(self._key(key))
        return current.get("data", {}) if current else {}

    async def close(self) -> None:
        return None
