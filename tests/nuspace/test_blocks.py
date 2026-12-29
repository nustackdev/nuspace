"""The Blocks that come with nuspace, in a space from the command line: two windows, the store, and a restart."""

from __future__ import annotations

import datetime

import pytest
from opened import OpenedSpace
from window import Window, until

import nu
import nuspace
import nustd.kv as kv
from nucell.cell import Cell
from nucell.errors import Missing
from nucell.store import ROOT
from nucell_std.state import state
from nuspace.std.blocks.editor import Label, Target
from nuspace.std.blocks.examples import Convert, Pass, Tick
from nuspace.std.blocks.inputs import Bounds, Choice, Date, Flag, Number
from nuspace.std.blocks.markdown import Text
from nuspace.std.blocks.table import Sheet


pytestmark = pytest.mark.timeout(60)

CONTROL = ("field", "control")
SETTINGS = ("field", "actions", "settings")
BLOCK = ("field", "actions", "item", "block")


class Page:
    """A Page of a space, with the Blocks that were added to it by name."""

    def __init__(self, space):
        self.space, self.blocks = space, {}

    async def add(self, recipe, **args):
        if not self.blocks:
            (self.id,) = await self.space.run(nuspace.add("nuspace.page", ROOT))
        (block,) = await self.space.run(nuspace.add(f"nuspace.{recipe}", self.id, **args))
        name = await self.space.run(Cell.from_id(block).name)
        self.blocks[name] = block
        return block

    async def write(self, term):
        await self.space.run(kv.atomic(term))

    async def read(self, ref):
        return await self.space.run(kv.atomic(nu.Object(ref)))

    def window(self, tab="testing1"):
        return Seen(self, tab)


class Seen(Window):
    """A window on that Page."""

    def __init__(self, page, tab):
        super().__init__(page.space.port, tab, f"/c/@{page.id}")
        self.page = page

    async def at(self, block, *names):
        """The path of what a Block drew."""
        at = await until(lambda: self.run_of(self.page.id), "the Page")
        cell = self.page.blocks[block]
        return (*await until(lambda: self.run_of(cell, at), block), *names)

    async def shows(self, block, *names, value, prop="value"):
        path = await self.at(block, *names)
        await until(
            lambda: path in self.tree and self.tree[path].get(prop) == value,
            f"{value!r} in {path}, which is {self.tree.get(path)}",
        )

    async def types(self, block, *names, value):
        await self.says(await self.at(block, *names), "change", value=value)


@pytest.fixture
def space(tmp_path):
    return OpenedSpace(tmp_path / "it")


#: By input: a value for its Recipe, one that is typed, what is kept then, and one that a program writes.
INPUTS = {
    "text_input": ("Basil", "Mint", (Text, "text", "Mint"), "Thyme"),
    "number_input": (4, 7, (Number, "number", 7), 7.5),
    "slider": (30, 55, (Number, "number", 55), 60),
    "switch": (True, False, (Flag, "flag", False), True),
    "checkbox": (True, False, (Flag, "flag", False), True),
    "select": ("One", "Two", (Text, "text", "Two"), "Three"),
    "date_picker": (
        "2026-10-06",
        "2026-10-07",
        (Date, "date", datetime.date(2026, 10, 7)),
        "2027-01-01",
    ),
}


async def test_an_input_is_the_same_in_all_windows_and_in_the_store(space):
    async with space:
        page = Page(space)
        for name, (value, *_) in INPUTS.items():
            await page.add(name, value=value)
        async with page.window() as window, page.window("testing2") as other:
            for name, (value, typed, (shape, slot, kept), written) in INPUTS.items():
                block = name
                await window.shows(block, "field", prop="label", value=name)
                await other.shows(block, *CONTROL, value=value)
                await window.types(block, *CONTROL, value=typed)
                await other.shows(block, *CONTROL, value=typed)
                ref = getattr(state(shape, page.blocks[block]), slot)
                assert await page.read(ref) == kept
                await page.write(ref.set(written))
                await window.shows(block, *CONTROL, value=written)
                await other.shows(block, *CONTROL, value=written)
            # Cleared, there is no number and no day.
            for block, shape in (("number_input", Number), ("date_picker", Date)):
                await window.types(block, *CONTROL, value=None)
                await other.shows(block, *CONTROL, value="")
                (slot,) = shape._slots
                assert not await page.read(getattr(state(shape, page.blocks[block]), slot).exists())
    async with space, page.window() as window:
        await window.shows("number_input", *CONTROL, value="")
        await window.shows("text_input", *CONTROL, value="Thyme")
        await window.shows("slider", *CONTROL, value=60)
    assert "failed" not in space.said.read_text()


async def test_the_config_of_an_input_is_live_and_kept(space):
    async with space:
        page = Page(space)
        slider = await page.add("slider", min=10, max=20, step=2)
        select = await page.add("select", options=["Red", "Blue"])
        async with page.window() as window, page.window("testing2") as other:
            for prop, value in {"min": 10, "max": 20, "step": 2, "value": 10}.items():
                await window.shows("slider", *CONTROL, prop=prop, value=value)
            await window.types("slider", *SETTINGS, "max", "control", value=50)
            await other.shows("slider", *CONTROL, prop="max", value=50)
            await other.shows("slider", *SETTINGS, "max", "control", value=50)
            await page.write(state(Bounds, slider).min.set(5))
            await window.shows("slider", *CONTROL, prop="min", value=5)
            # Cleared, it is what it is when nobody says.
            await window.types("slider", *SETTINGS, "max", "control", value=None)
            await other.shows("slider", *CONTROL, prop="max", value=100)

            await window.types("select", *SETTINGS, "options", "control", value=["Red"])
            red = [{"value": "Red", "label": "Red"}]
            await other.shows("select", *CONTROL, prop="options", value=red)
            assert await page.read(state(Choice, select).options) == ["Red"]

    async with space, page.window() as window:
        await window.shows("slider", *CONTROL, prop="min", value=5)
        await window.shows("select", *CONTROL, prop="options", value=red)
    assert "failed" not in space.said.read_text()


async def test_a_label_is_any_line_and_the_name_while_there_is_none(space):
    async with space:
        page = Page(space)
        await page.add("select", label="Monthly budget")
        # Its cell has a plain name, also beside another one.
        second = await page.add("select", label="Monthly budget")
        assert list(page.blocks) == ["select", "select-2"]
        row, kept = (*SETTINGS, "label", "control"), state(Label, second).label
        async with page.window() as window, page.window("testing2") as other:

            async def is_called(label):
                for each in (window, other):
                    await each.shows("select-2", "field", prop="label", value=label)
                    await each.shows("select-2", *row, value=label)

            await is_called("Monthly budget")
            await window.types("select-2", *row, value="  How hot,\nin °C? ")
            await is_called("How hot, in °C?")
            # Cleared, its name is back, and goes along with that.
            for blank in ("", "  "):
                await window.types("select-2", *row, value=blank)
                await is_called("select-2")
                assert not await page.read(kept.exists())
            await space.run(Cell.from_id(second).set_name("budget"))
            await is_called("budget")
            await other.types("select-2", *row, value="Food & rent")
            await is_called("Food & rent")
            assert await space.run(Cell.from_id(second).name) == "budget"
            await window.shows("select", "field", prop="label", value="Monthly budget")
    async with space, page.window() as window:
        await window.shows("select-2", "field", prop="label", value="Food & rent")
    assert "failed" not in space.said.read_text()


async def test_an_input_can_edit_the_value_of_another_block(space):
    async with space:
        page = Page(space)
        first = await page.add("number_input", value=4)
        second = await page.add("slider", value=30)
        third = await page.add("slider", label="The third", target=first)
        page.blocks["third"] = third
        with pytest.raises(Missing):
            await page.add("slider", target="nope")
        number = state(Number, first).number
        target = state(Target, second).target
        path, lies_at = (*BLOCK, "control"), await space.run(Cell.from_id(first).path())
        async with page.window() as window:
            await window.shows("third", *CONTROL, value=4)
            await window.shows("third", *path, value=lies_at)
            for asked in ("../number_input", first):
                await window.types("slider", *path, value=asked)
                await window.shows("slider", *CONTROL, value=4)
                assert await page.read(target) == first
                await window.types("slider", *path, value=" ")
                await window.shows("slider", *CONTROL, value=30)
                assert not await page.read(target.exists())

            # One that isn't there changes nothing, and says so.
            await window.types("slider", *path, value=lies_at)
            await window.shows("slider", *CONTROL, value=4)
            for asked in ("../nope", "no path"):
                await window.types("slider", *path, value=asked)
                await window.shows("slider", *BLOCK, prop="error", value=f"No block at {asked}")
            await window.types("slider", *CONTROL, value=9)
            await window.shows("number_input", *CONTROL, value=9)
            await window.shows("third", *CONTROL, value=9)
            assert await page.read(number) == 9
            assert await page.read(state(Number, second).number) == 30

            # A new name is no matter. Removed, it says so, until it is back.
            await space.run(Cell.from_id(first).set_name("herbs"))
            await space.run(Cell.from_id(first).detach())
            gone = "The block it edits was removed"
            await window.shows("slider", "field", prop="error", value=gone)
            await page.write(number.set(12))
            await space.run(Cell.from_id(page.id).append(first))
            await window.shows("slider", "field", prop="error", value="")
            await window.shows("slider", *CONTROL, value=12)
    async with space, page.window() as window:
        await window.shows("slider", *CONTROL, value=12)
        await window.shows("third", *CONTROL, value=12)
    assert "failed" not in space.said.read_text()


async def test_a_table_is_what_is_kept(space):
    async with space:
        page = Page(space)
        await page.add("table")
        columns = ["herb", {"key": "dry", "label": "Dry", "kind": "bool"}]
        herbs = [{"herb": "Basil", "dry": True}, {"herb": "Mint", "dry": False}]
        table = await page.add("table", rows=herbs, columns=columns)
        sheet = state(Sheet, table)

        async def rows(window, *rows, block="table-2"):
            path = await window.at(block, "table")
            shown = [{"_key": key, **row} for key, row in rows]
            await until(lambda: window.tree.get(path, {}).get("rows") == shown, f"the rows {shown}")

        async with page.window() as window, page.window("testing2") as other:
            await rows(window, ("r1", {}), ("r2", {}), ("r3", {}), block="table")
            await rows(other, ("r1", herbs[0]), ("r2", herbs[1]))
            at = await window.at("table-2", "table")
            await window.says(at, "edit", key="r2", row_index=1, column="herb", value="Sage")
            await until(lambda: "Sage" in str(other.frames))
            assert await page.read(sheet.rows["r2"].cells["herb"]) == "Sage"
            await window.says(at, "delete", keys=["r1"], row_indexes=[0])
            await page.write(sheet.rows["a0"].cells["herb"].set("Thyme"))
            await until(lambda: "Thyme" in str(other.frames))
    async with space, page.window() as window:
        # One that a program adds without a place is last.
        await rows(window, ("r2", {"herb": "Sage", "dry": False}), ("a0", {"herb": "Thyme"}))
    assert "failed" not in space.said.read_text()


async def test_the_examples_do_what_they_say(space):
    async with space:
        page = Page(space)
        password = await page.add("password", length=12, symbols=False)
        converter = await page.add("converter", kind="Temperature", amount=100)
        await page.add("converter", kind="Length", left="mi", right="km")
        ticker = await page.add("ticker", start=40)
        shown = ("body", "shown", "password")
        left, right = ("body", "sides", "left"), ("body", "sides", "right")
        async with page.window() as window, page.window("testing2") as other:
            first = await page.read(state(Pass, password).password)
            assert (len(first), first.isalnum()) == (12, True)
            await window.shows("password", *shown, value=first)
            await window.types("password", "body", "characters", "charset", "digits", value=False)
            await window.types("password", "body", "characters", "charset", "upper", value=False)
            await window.types("password", "body", "length", value=30)
            await other.shows("password", "body", "length", value=30)
            drawn = await page.read(state(Pass, password).password)
            assert (len(drawn), drawn.isalpha(), drawn.islower()) == (30, True, True)
            await other.shows("password", *shown, value=drawn)
            await window.says(await window.at("password", "body", "shown", "generate"), "click")
            at = await other.at("password", *shown)
            await until(lambda: other.tree[at]["value"] != drawn)

            await window.shows("converter-2", *right, "amount", value=1.60934)
            await window.shows("converter", *right, "amount", value=212)
            await window.types("converter", *right, "amount", value=32)
            await other.shows("converter", *left, "amount", value=0)
            await window.types("converter", *left, "amount", value=None)
            await window.types("converter", "body", "kind", value="Mass")
            await other.shows("converter", *right, "unit", value="g")
            await other.shows("converter", *right, "amount", value=1000)
            # A unit of the kind before is none of this one.
            await window.types("converter", *right, "unit", value="K")
            await window.types("converter", *right, "unit", value="lb")
            await other.shows("converter", *right, "amount", value=2.20462)
            await page.write(state(Convert, converter).base.set(2))
            await window.shows("converter", *left, "amount", value=2)

            # Up from where it began.
            await window.shows("ticker", "seconds", value="42")
        kept = await page.read(state(Tick, ticker).n)
    async with space, page.window() as window:
        await window.shows("converter", *right, "unit", value="lb")
        at = await window.at("ticker", "seconds")
        await until(lambda: int(window.tree.get(at, {}).get("value") or 0) > kept)
    assert "failed" not in space.said.read_text()
