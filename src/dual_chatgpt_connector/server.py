from __future__ import annotations

import asyncio
import os
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from .browser_bridge import BrowserBridge
from .task_store import TaskStore


APP_NAME = "dual-chatgpt-connector"
DATA_DIR = Path(os.environ.get("DUAL_CHATGPT_DATA", Path.cwd() / "data"))

mcp = FastMCP(APP_NAME)
bridge = BrowserBridge(DATA_DIR)
store = TaskStore(DATA_DIR / "bridge.sqlite3")
_initialized = False
_init_lock = asyncio.Lock()


async def ensure_initialized() -> None:
    global _initialized
    if _initialized:
        return
    async with _init_lock:
        if not _initialized:
            await store.initialize()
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
async def delegate_to_account_2(prompt: str) -> dict:
    """Send a task to ChatGPT account 2, wait for its answer, and save the handoff."""
    await ensure_initialized()
    task_id = await store.create(prompt)
    try:
        answer = await bridge.send_to_account_2(prompt)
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


def main() -> None:
    mcp.run(transport="stdio")
