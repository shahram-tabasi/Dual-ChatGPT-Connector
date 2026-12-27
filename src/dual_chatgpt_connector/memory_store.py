"""Persistent shared memory and project handoffs in the local SQLite database.

Any MCP client configured to use this same database can read the same entries.
This is application memory, not ChatGPT's built-in account memory.
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import aiosqlite


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class MemoryStore:
    def __init__(self, database_path: Path) -> None:
        self.database_path = database_path

    async def initialize(self) -> None:
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        async with aiosqlite.connect(self.database_path) as db:
            await db.execute("""CREATE TABLE IF NOT EXISTS memory (
                key TEXT PRIMARY KEY, value TEXT NOT NULL,
                updated_by TEXT NOT NULL, updated_at TEXT NOT NULL
            )""")
            await db.execute("""CREATE TABLE IF NOT EXISTS handoffs (
                handoff_id TEXT PRIMARY KEY, project TEXT NOT NULL,
                author TEXT NOT NULL, summary TEXT NOT NULL,
                decisions TEXT NOT NULL, next_steps TEXT NOT NULL,
                created_at TEXT NOT NULL
            )""")
            await db.commit()

    async def set(self, key: str, value: str, author: str) -> None:
        async with aiosqlite.connect(self.database_path) as db:
            await db.execute(
                """INSERT INTO memory(key,value,updated_by,updated_at)
                   VALUES(?,?,?,?) ON CONFLICT(key) DO UPDATE SET
                   value=excluded.value, updated_by=excluded.updated_by,
                   updated_at=excluded.updated_at""",
                (key, value, author, _now()),
            )
            await db.commit()

    async def get(self, key: str) -> dict | None:
        async with aiosqlite.connect(self.database_path) as db:
            db.row_factory = aiosqlite.Row
            cur = await db.execute(
                "SELECT key,value,updated_by,updated_at FROM memory WHERE key=?",
                (key,),
            )
            row = await cur.fetchone()
        return dict(row) if row else None

    async def delete(self, key: str) -> bool:
        async with aiosqlite.connect(self.database_path) as db:
            cur = await db.execute("DELETE FROM memory WHERE key=?", (key,))
            await db.commit()
            return cur.rowcount > 0

    async def search(self, query: str, limit: int = 20) -> list[dict]:
        pattern = f"%{query}%"
        async with aiosqlite.connect(self.database_path) as db:
            db.row_factory = aiosqlite.Row
            cur = await db.execute(
                """SELECT key,value,updated_by,updated_at FROM memory
                   WHERE key LIKE ? OR value LIKE ?
                   ORDER BY updated_at DESC LIMIT ?""",
                (pattern, pattern, max(1, min(limit, 100))),
            )
            return [dict(row) for row in await cur.fetchall()]

    async def save_handoff(
        self, project: str, author: str, summary: str,
        decisions: str = "", next_steps: str = "",
    ) -> str:
        handoff_id = str(uuid4())
        async with aiosqlite.connect(self.database_path) as db:
            await db.execute(
                """INSERT INTO handoffs(handoff_id,project,author,summary,
                   decisions,next_steps,created_at) VALUES(?,?,?,?,?,?,?)""",
                (handoff_id, project, author, summary, decisions, next_steps, _now()),
            )
            await db.commit()
        return handoff_id

    async def latest_handoff(self, project: str) -> dict | None:
        async with aiosqlite.connect(self.database_path) as db:
            db.row_factory = aiosqlite.Row
            cur = await db.execute(
                """SELECT * FROM handoffs WHERE project=?
                   ORDER BY created_at DESC LIMIT 1""",
                (project,),
            )
            row = await cur.fetchone()
        return dict(row) if row else None
