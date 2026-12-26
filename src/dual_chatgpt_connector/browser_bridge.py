from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from playwright.async_api import BrowserContext, Page, async_playwright


CHATGPT_URL = "https://chatgpt.com/"


class BrowserBridge:
    """Owns two isolated, visible persistent Chromium sessions."""

    def __init__(self, data_dir: Path, timeout_seconds: int = 180) -> None:
        self.data_dir = data_dir
        self.timeout_seconds = timeout_seconds
        self._playwright: Any = None
        self._contexts: dict[str, BrowserContext] = {}
        self._pages: dict[str, Page] = {}

    async def open_sessions(self) -> dict[str, str]:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        if self._playwright is None:
            self._playwright = await async_playwright().start()

        result: dict[str, str] = {}
        for account in ("account1", "account2"):
            page = self._pages.get(account)
            if page is not None and not page.is_closed():
                result[account] = "already_open"
                continue

            profile = self.data_dir / "profiles" / account
            profile.mkdir(parents=True, exist_ok=True)
            context = await self._playwright.chromium.launch_persistent_context(
                user_data_dir=str(profile),
                headless=False,
                viewport={"width": 1440, "height": 1000},
                args=["--disable-blink-features=AutomationControlled"],
            )
            pages = context.pages
            page = pages[0] if pages else await context.new_page()
            await page.goto(CHATGPT_URL, wait_until="domcontentloaded")
            self._contexts[account] = context
            self._pages[account] = page
            result[account] = "opened_login_manually"
        return result

    def status(self) -> dict[str, Any]:
        output: dict[str, Any] = {}
        for account in ("account1", "account2"):
            page = self._pages.get(account)
            output[account] = {
                "browser_open": bool(page and not page.is_closed()),
                "url": page.url if page and not page.is_closed() else None,
            }
        return output

    async def _composer(self, page: Page):
        candidates = [
            page.locator("#prompt-textarea"),
            page.locator("div[contenteditable='true'][data-testid='message-input']"),
            page.locator("div[contenteditable='true']"),
        ]
        for locator in candidates:
            try:
                await locator.first.wait_for(state="visible", timeout=2500)
                return locator.first
            except Exception:
                continue
        raise RuntimeError(
            "ChatGPT message composer was not found. Confirm you are signed in "
            "and that the ChatGPT page has finished loading."
        )

    async def _require_page(self, account: str) -> Page:
        page = self._pages.get(account)
        if page is None or page.is_closed():
            raise RuntimeError(
                f"{account} browser is not open. Call open_account_sessions first."
            )
        return page

    async def send_to_account_2(self, prompt: str) -> str:
        if not prompt.strip():
            raise ValueError("Prompt must not be empty.")
        page = await self._require_page("account2")
        composer = await self._composer(page)

        assistant_messages = page.locator("[data-message-author-role='assistant']")
        before_count = await assistant_messages.count()
        await composer.fill(prompt)
        await composer.press("Enter")

        deadline = asyncio.get_running_loop().time() + self.timeout_seconds
        last_text = ""
        stable_checks = 0
        while asyncio.get_running_loop().time() < deadline:
            await asyncio.sleep(1.5)
            count = await assistant_messages.count()
            if count <= before_count:
                continue
            current = (await assistant_messages.last.inner_text()).strip()
            if current and current == last_text:
                stable_checks += 1
            else:
                stable_checks = 0
                last_text = current

            # Require several unchanged observations so we don't return a partial answer.
            if current and stable_checks >= 3:
                # Avoid returning while ChatGPT is still streaming a response.
                stop_controls = [
                    page.locator('[data-testid="stop-button"]'),
                    page.locator('button[aria-label*="Stop"]'),
                    page.locator('button[aria-label*="Stop generating"]'),
                ]
                generating = False
                for control in stop_controls:
                    try:
                        if await control.first.is_visible(timeout=250):
                            generating = True
                            break
                    except Exception:
                        continue
                if not generating:
                    return current

        raise TimeoutError(
            "Timed out waiting for a stable assistant response in account 2. "
            "Check the browser; it may be waiting for login, a challenge, or user input."
        )

    async def stage_in_account_1(self, text: str) -> str:
        if not text.strip():
            raise ValueError("Answer text must not be empty.")
        page = await self._require_page("account1")
        composer = await self._composer(page)
        await composer.fill(text)
        return "Answer staged in account 1's composer. Review it and press Send manually."

    async def close(self) -> None:
        for context in list(self._contexts.values()):
            try:
                await context.close()
            except Exception:
                pass
        self._contexts.clear()
        self._pages.clear()
        if self._playwright is not None:
            await self._playwright.stop()
            self._playwright = None
