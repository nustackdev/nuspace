"""A real browser, on the bundle that nuspace serves. Build that first, with ``make web-build``."""

from __future__ import annotations

from pathlib import Path

import pytest_asyncio
from playwright.async_api import async_playwright, expect


#: Milliseconds a step may take on a very busy machine. Reached only when something is broken.
PATIENCE = 20_000


def _chromium():
    """The newest one that is there, or the one that this playwright asks for."""
    found = Path.home().glob(".cache/ms-playwright/chromium-*/*/chrome")
    return max(found, key=lambda path: int(path.parts[-3].split("-")[1]), default=None)


@pytest_asyncio.fixture
async def browser():
    """Opens windows of one browser: ``await browser.new_page()``. An error in one fails the test."""
    expect.set_options(timeout=PATIENCE)
    errors = []
    async with async_playwright() as playwright:
        chromium = await playwright.chromium.launch(
            executable_path=_chromium(),
            # A camera and a microphone that are there, and allowed.
            args=["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"],
        )
        context = await chromium.new_context(viewport={"width": 1280, "height": 800})
        context.set_default_timeout(PATIENCE)
        context.on("weberror", lambda error: errors.append(str(error.error)))
        yield context
        await chromium.close()
    assert not errors
