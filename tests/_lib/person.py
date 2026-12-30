"""What a person sees and does in one window: the sidebar, the stage, the desks, the tray, and drags between them."""

from __future__ import annotations

from playwright.async_api import expect


__all__ = ["Person"]

#: What says, wherever a drag is, what a drop there does.
SAID = ", ".join(
    [
        "[data-drop-hint]",
        "[data-drop-region]",
        "[data-desk-line]",
        "[data-slot=tray-drop-label]",
    ]
)


class Person:
    def __init__(self, window):
        self.window, self.mouse = window, window.mouse
        self.stage = window.get_by_role("main")
        self.bar = window.get_by_role("toolbar", name="Tray")
        self.items = self.bar.locator("[data-slot=tray-item-button]")
        self.open = window.locator("[data-slot=tray][data-state=open]")

    # -- The sidebar and the stage --------------------------------------------

    def desk(self, name):
        return self.window.locator("aside:visible").get_by_role("region", name=name, exact=True)

    def row(self, name, desk="Space"):
        text = self.window.get_by_text(name, exact=True)
        return self.desk(desk).get_by_role("treeitem").filter(has=text)

    def viewer(self, name):
        return self.stage.get_by_role("region", name=name, exact=True)

    def header(self, name):
        return self.viewer(name).locator("header")

    async def lists(self, desk, *names):
        """The rows of a desk, or of ``Space``, each with a dot for every step it is in."""
        said = (
            "rows => rows.map(r => '.'.repeat(Math.max(0, r.ariaLevel - 1)) + r.innerText.trim())"
        )
        await self._until(self.desk(desk).locator("[role=treeitem]").evaluate_all, said, names)

    async def shows(self, *names):
        """The names of what the stage shows, column by column, ``/`` between two of one column."""
        said = """main => [...main.querySelectorAll('[data-column]')].map(column =>
            [...column.querySelectorAll('[data-viewer]')].map(v => v.ariaLabel).join('/'))"""
        await self._until(self.stage.evaluate, said, names)

    async def _until(self, ask, said, names):
        for _ in range(200):
            now = await ask(said)
            if now == list(names):
                return
            await self.window.wait_for_timeout(50)
        raise AssertionError(f"{now}, not {list(names)}")

    async def pick(self, on, what):
        await on.click(button="right")
        await self.window.get_by_role("menuitem", name=what, exact=True).click()

    # -- The tray ---------------------------------------------------------------

    def item(self, name):
        return self.bar.get_by_role("button", name=name, exact=True)

    def small(self, name):
        """The window of a Cell in the tray."""
        return self.window.get_by_role("dialog", name=name, exact=True)

    async def layout(self, mode):
        await self.bar.get_by_role("button", name="Layout").click()
        await self.window.get_by_role("menuitemradio", name=mode).click()

    # -- Dragging -----------------------------------------------------------------

    async def drag(self, what, onto, x=0.5, y=0.5, says=None):
        """Drag by the left end of ``what`` to a part of ``onto``, once it says what the drop does."""
        box = await what.bounding_box()
        at = box["x"] + min(box["width"] / 2, 60), box["y"] + min(box["height"] / 2, 14)
        await self.mouse.move(*at)
        await self.mouse.down()
        # The bar of an empty tray comes up only for a drag.
        await self.mouse.move(at[0] + 10, at[1] + 10, steps=3)
        await expect(onto).to_be_visible()
        box = await onto.bounding_box()
        at = box["x"] + box["width"] * x, box["y"] + box["height"] * y
        # First over its middle, as an edge of a row counts only after a rest on it.
        await self.mouse.move(at[0], box["y"] + box["height"] / 2, steps=5)
        said = self.window.locator(SAID)
        same = 0
        for nudge in range(200):
            # A desk may still be scrolling to what it shows.
            if box != (box := await onto.bounding_box()):
                at, same = (box["x"] + box["width"] * x, box["y"] + box["height"] * y), 0
            await self.mouse.move(at[0] + nudge % 2, at[1])
            await self.window.wait_for_timeout(20)
            there = await said.count() and (says is None or await said.first.inner_text() == says)
            # What it passed on the way may have said the same.
            same = same + 1 if there else 0
            if same == 20:
                break
        if says:
            await expect(said).to_have_text(says)
        await self.mouse.up()
        await expect(said).to_have_count(0)
