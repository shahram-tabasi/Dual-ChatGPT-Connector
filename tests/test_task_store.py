from pathlib import Path

import pytest

from dual_chatgpt_connector.task_store import TaskStore


@pytest.mark.asyncio
async def test_task_lifecycle(tmp_path: Path) -> None:
    store = TaskStore(tmp_path / "bridge.sqlite3")
    await store.initialize()

    task_id = await store.create("Review this design")
    await store.finish(task_id, "Looks good")

    tasks = await store.recent()
    assert len(tasks) == 1
    assert tasks[0]["task_id"] == task_id
    assert tasks[0]["status"] == "completed"
    assert tasks[0]["answer"] == "Looks good"


@pytest.mark.asyncio
async def test_failed_task_is_recorded(tmp_path: Path) -> None:
    store = TaskStore(tmp_path / "bridge.sqlite3")
    await store.initialize()

    task_id = await store.create("Run a task")
    await store.fail(task_id, "Browser not open")

    tasks = await store.recent()
    assert tasks[0]["task_id"] == task_id
    assert tasks[0]["status"] == "failed"
    assert tasks[0]["answer"] == "Browser not open"
