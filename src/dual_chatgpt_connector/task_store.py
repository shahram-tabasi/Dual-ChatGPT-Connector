from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import aiosqlite


class TaskStore:
    def __init__(self, database_path: Path) -> None:
        self.database_path = database_path

    async def initialize(self) -> None:
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        async with aiosqlite.connect(self.database_path) as db:
            await db.execute(
                """CREATE TABLE IF NOT EXISTS tasks (
                    task_id TEXT PRIMARY KEY,
                    prompt TEXT NOT NULL,
                    status TEXT NOT NULL,
                    answer TEXT,
                    created_at TEXT NOT NULL,
                    completed_at TEXT
                )"""
            )
            await db.commit()

    async def create(self, prompt: str) -> str:
        task_id = str(uuid4())
        now = datetime.now(timezone.utc).isoformat()
        async with aiosqlite.connect(self.database_path) as db:
            await db.execute(
                "INSERT INTO tasks(task_id,prompt,status,created_at) VALUES(?,?,?,?)",
                (task_id, prompt, "running", now),
            )
            await db.commit()
        return task_id

    async def finish(self, task_id: str, answer: str) -> None:
        now = datetime.now(timezone.utc).isoformat()
        async with aiosqlite.connect(self.database_path) as db:
            await db.execute(
                "UPDATE tasks SET status=?, answer=?, completed_at=? WHERE task_id=?",
                ("completed", answer, now, task_id),
            )
            await db.commit()

    async def fail(self, task_id: str, error: str) -> None:
        async with aiosqlite.connect(self.database_path) as db:
            await db.execute(
                "UPDATE tasks SET status=?, answer=? WHERE task_id=?",
                ("failed", error, task_id),
            )
            await db.commit()

    async def recent(self, limit: int = 10) -> list[dict]:
        async with aiosqlite.connect(self.database_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                "SELECT task_id,prompt,status,answer,created_at,completed_at "
                "FROM tasks ORDER BY created_at DESC LIMIT ?",
                (max(1, min(limit, 50)),),
            )
            rows = await cursor.fetchall()
        return [dict(row) for row in rows]
