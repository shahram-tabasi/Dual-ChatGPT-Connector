from pathlib import Path

import pytest

from dual_chatgpt_connector.memory_store import MemoryStore


@pytest.mark.asyncio
async def test_shared_memory_set_get_update_delete(tmp_path: Path) -> None:
    store = MemoryStore(tmp_path / "bridge.sqlite3")
    await store.initialize()
    await store.set("stack", "Python 3.13", author="account1")
    item = await store.get("stack")
    assert item and item["value"] == "Python 3.13"
    assert item["updated_by"] == "account1"
    await store.set("stack", "Python 3.12", author="account2")
    item = await store.get("stack")
    assert item and item["value"] == "Python 3.12"
    assert item["updated_by"] == "account2"
    assert await store.delete("stack") is True
    assert await store.get("stack") is None


@pytest.mark.asyncio
async def test_memory_search_and_handoff(tmp_path: Path) -> None:
    store = MemoryStore(tmp_path / "bridge.sqlite3")
    await store.initialize()
    await store.set("project:alpha:db", "Use PostgreSQL", author="account1")
    assert (await store.search("PostgreSQL"))[0]["key"] == "project:alpha:db"
    await store.save_handoff("alpha", "account1", "Current state", "Decision A", "Next B")
    handoff = await store.latest_handoff("alpha")
    assert handoff and handoff["summary"] == "Current state"
    assert handoff["decisions"] == "Decision A"
