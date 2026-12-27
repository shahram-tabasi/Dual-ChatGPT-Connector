from __future__ import annotations

import asyncio
import os
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from .browser_bridge import BrowserBridge
from .memory_store import MemoryStore
from .task_store import TaskStore


APP_NAME = "dual-chatgpt-connector"
DATA_DIR = Path(os.environ.get("DUAL_CHATGPT_DATA", Path.cwd() / "data"))

mcp = FastMCP(APP_NAME)
bridge = BrowserBridge(DATA_DIR)
store = TaskStore(DATA_DIR / "bridge.sqlite3")
memory = MemoryStore(DATA_DIR / "bridge.sqlite3")
_initialized = False
_init_lock = asyncio.Lock()


async def ensure_initialized() -> None:
    global _initialized
    if _initialized:
        return
    async with _init_lock:
        if not _initialized:
            await store.initialize()
            await memory.initialize()
            _initialized = True


@mcp.tool()
async def open_account_sessions() -> dict:
    """Open two separate visible ChatGPT browser sessions for manual sign-in."""
    await ensure_initialized()
    return await bridge.open_sessions()


@mcp.tool()
async def get_connector_status() -> dict:
    """Return whether the two isolated ChatGPT browser sessions are open."""
    await ensure_initialized()
    return bridge.status()


@mcp.tool()
async def delegate_to_account_2(prompt: str, project: str = "") -> dict:
    """Send a task to account 2; optionally prepend the latest saved project handoff."""
    await ensure_initialized()
    task_id = await store.create(prompt)
    task_prompt = prompt
    if project.strip():
        handoff = await memory.latest_handoff(project.strip())
        related_memory = await memory.search(project.strip(), limit=20)
        if handoff or related_memory:
            handoff_text = (
                f"Last summary: {handoff['summary']}\n"
                f"Decisions: {handoff['decisions']}\n"
                f"Next steps: {handoff['next_steps']}\n"
                if handoff else "No saved project handoff exists yet.\n"
            )
            task_prompt = (
                f"PROJECT CONTEXT: {project.strip()}\n"
                f"{handoff_text}"
                f"Shared memory entries: {related_memory}\n\n"
                f"Continue from this state. Respect recorded decisions unless you explain "
                f"why a change is needed.\n\nNEW TASK:\n{prompt}"
            )
    try:
        answer = await bridge.send_to_account_2(task_prompt)
        await store.finish(task_id, answer)
        return {"task_id": task_id, "status": "completed", "answer": answer}
    except Exception as exc:
        await store.fail(task_id, str(exc))
        return {"task_id": task_id, "status": "failed", "error": str(exc)}


@mcp.tool()
async def stage_answer_in_account_1(answer: str) -> dict:
    """Place an answer in account 1's composer without sending it."""
    await ensure_initialized()
    message = await bridge.stage_in_account_1(answer)
    return {"staged": True, "message": message}


@mcp.tool()
async def list_recent_tasks(limit: int = 10) -> list[dict]:
    """List recent handoff tasks and their status."""
    await ensure_initialized()
    return await store.recent(limit)



@mcp.tool()
async def memory_set(key: str, value: str, account: str = "account1") -> dict:
    """Create or update a persistent shared-memory entry for both connected workflows."""
    await ensure_initialized()
    if not key.strip() or not value.strip():
        raise ValueError("Key and value must not be empty.")
    if account not in {"account1", "account2"}:
        raise ValueError("account must be account1 or account2.")
    await memory.set(key.strip(), value, author=account)
    return {"saved": True, "key": key.strip(), "updated_by": account}


@mcp.tool()
async def memory_get(key: str) -> dict:
    """Read one persistent shared-memory entry by key."""
    await ensure_initialized()
    item = await memory.get(key.strip())
    return item if item else {"found": False, "key": key}


@mcp.tool()
async def memory_search(query: str, limit: int = 20) -> list[dict]:
    """Search shared memory entries by key or content."""
    await ensure_initialized()
    return await memory.search(query, limit)


@mcp.tool()
async def memory_delete(key: str) -> dict:
    """Delete one shared-memory entry."""
    await ensure_initialized()
    return {"deleted": await memory.delete(key.strip()), "key": key}


@mcp.tool()
async def save_project_handoff(
    project: str, account: str, summary: str,
    decisions: str = "", next_steps: str = "",
) -> dict:
    """Save project context, decisions, and next steps for the other account."""
    await ensure_initialized()
    if not project.strip() or not summary.strip():
        raise ValueError("Project and summary must not be empty.")
    if account not in {"account1", "account2"}:
        raise ValueError("account must be account1 or account2.")
    handoff_id = await memory.save_handoff(
        project.strip(), account, summary, decisions, next_steps
    )
    return {"saved": True, "handoff_id": handoff_id, "project": project.strip()}


@mcp.tool()
async def get_project_handoff(project: str) -> dict:
    """Get the most recent saved handoff for a project."""
    await ensure_initialized()
    item = await memory.latest_handoff(project.strip())
    return item if item else {"found": False, "project": project}


def main() -> None:
    mcp.run(transport="stdio")
