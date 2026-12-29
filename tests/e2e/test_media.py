"""Files that are dropped on a Page, or taken there: they are seen, and are there again after a reload."""

from __future__ import annotations

import base64
import struct
import zlib

import pytest
from opened import OpenedSpace
from playwright.async_api import expect

import nuspace
from nucell.store import ROOT
from nucell_std.blob import Blobs


pytestmark = pytest.mark.timeout(120)

#: Says so in the title of the page that it runs in.
SCRIPT = "<html><body>mine<script>document.title = 'ran'</script></body></html>"

DROP = """(zone, [name, mime, data]) => {
    const bytes = Uint8Array.from(atob(data), (char) => char.charCodeAt(0))
    const dataTransfer = new DataTransfer()
    dataTransfer.items.add(new File([bytes], name, { type: mime }))
    for (const type of ["dragenter", "dragover", "drop"])
        zone.dispatchEvent(new DragEvent(type, { bubbles: true, cancelable: true, dataTransfer }))
}"""


def png(width, height):
    """A red image of this size."""

    def chunk(kind, data):
        check = struct.pack("!I", zlib.crc32(kind + data))
        return struct.pack("!I", len(data)) + kind + data + check

    rows = zlib.compress((b"\0" + b"\xff\0\0" * width) * height)
    head = struct.pack("!IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head) + chunk(b"IDAT", rows) + chunk(b"IEND", b"")


async def opened(space, browser, *names):
    """A window on a Page with these Blocks, and each of them."""
    (page,) = await space.run(nuspace.add("nuspace.page", ROOT))
    ids = [(await space.run(nuspace.add(f"nuspace.{name}", page)))[0] for name in names]
    window = await browser.new_page()
    await window.goto(f"http://127.0.0.1:{space.port}/c/page")
    return window, *(window.locator(f'[data-block="{id}"]') for id in ids)


async def test_an_image_is_dropped_seen_and_there_after_a_reload(tmp_path, browser):
    async with OpenedSpace(tmp_path / "it") as space:
        window, block, second = await opened(space, browser, "image", "image")
        # The other one is pointed at it.
        await second.get_by_role("button", name="Config").click()
        path = window.get_by_role("dialog").get_by_label("Block")
        await path.fill("../image")
        await path.press("Enter")
        await window.keyboard.press("Escape")
        given = ["red.png", "image/png", base64.b64encode(png(320, 200)).decode()]
        await block.get_by_text("Drop an image").evaluate(DROP, given)
        for _ in range(2):
            await expect(block.get_by_text("Drop an image to replace it")).to_be_visible()
            image = block.locator('img[alt="red.png"]')
            await expect(image).to_be_visible()
            assert await image.evaluate("(it) => it.decode().then(() => it.naturalWidth)") == 320
            await expect(second.locator('img[alt="red.png"]')).to_be_visible()
            await window.reload()


async def test_a_photo_and_a_sound_are_taken_and_there_after_a_reload(tmp_path, browser):
    async with OpenedSpace(tmp_path / "it") as space:
        window, camera, mic = await opened(space, browser, "camera", "mic")
        await camera.get_by_text("Open camera").click()
        await camera.get_by_role("button", name="Take photo").click()
        await mic.get_by_text("Record", exact=True).click()
        await window.wait_for_timeout(1000)
        await mic.get_by_text("Stop", exact=True).click()
        for _ in range(2):
            await expect(camera.get_by_role("button", name="New photo")).to_be_visible()
            await expect(camera.locator("img")).to_be_visible()
            # Until it is kept, the recorder has it too, to play.
            await expect(mic.get_by_text("Record", exact=True)).to_be_visible()
            await expect(mic.get_by_role("button", name="Play", exact=True)).to_be_visible()
            await window.reload()

        # It has no video yet, and its photo is there again after.
        await camera.get_by_role("button", name="Config").click()
        config = window.get_by_role("dialog")
        await config.get_by_role("radio", name="Video").click()
        await window.keyboard.press("Escape")
        await expect(camera.locator("img")).to_have_count(0)
        await camera.get_by_text("Open camera").click()
        await expect(camera.get_by_role("button", name="Start recording")).to_be_visible()
        await camera.get_by_role("button", name="Config").click()
        await config.get_by_role("radio", name="Photo").click()
        await expect(camera.locator("img")).to_be_visible()


async def test_a_page_that_was_uploaded_runs_nothing(tmp_path, browser):
    async with OpenedSpace(tmp_path / "it") as space:
        blob = await space.run(Blobs.put(SCRIPT.encode(), mime="text/html"))
        window = await browser.new_page()
        await window.goto(f"http://127.0.0.1:{space.port}/blobs/{blob}")
        await expect(window.get_by_text("mine")).to_be_visible()
        assert await window.title() == ""
        assert await window.evaluate("window.origin") == "null"
