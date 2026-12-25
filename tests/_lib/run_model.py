"""A space whose cells are run, for the tests of ``run`` and of ``Here``."""

from __future__ import annotations

import asyncio
from contextlib import contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING

from cell_model import PATIENCE, Cells
from run_specs import GIVEN

from nuspace.cell import Cell, add
from nuspace.run import run
from nuspace.store import ROOT


if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

    import nu


__all__ = ["Runs", "content"]


def content(spec: str, args: str = "") -> dict[str, str]:
    """A content of the package ``running``, or of another when ``spec`` names it."""
    return {"spec": spec if "." in spec else f"running.{spec}", "version": "0.1.0", "args": args}


@dataclass
class Runs:
    """Makes cells, runs them, and tells what their programs said."""

    cells: Cells
    #: What ``meanwhile`` started last.
    task: asyncio.Task | None = None

    @property
    def said(self) -> list:
        """What was noted in ``Held.log`` so far."""
        return self.cells.held["log"]

    def cell(self, name: str, spec: str, args: str = "", parent: str = ROOT) -> str:
        """A new cell with a Spec of ``running``. Returns its id."""
        return self.cells.made(add, parent, name, **content(spec, args))

    def does(self, name: str, term: nu.Nu, parent: str = ROOT) -> str:
        """A new cell whose program is ``term``. Returns its id."""
        key = f"{len(GIVEN)}"
        GIVEN[key] = term
        return self.cell(name, "given", f"args = {{'key': {key!r}}}", parent)

    async def run(self, cell: str) -> list:
        """Run ``cell`` to its end. Returns what was said meanwhile."""
        before = len(self.said)
        await self.cells.run(run(Cell(cell)))
        return self.said[before:]

    async def until(self, holds: Callable[[], object]) -> None:
        """Wait until ``holds``. What runs meanwhile raises here when it fails."""

        async def look() -> None:
            while not holds():
                if self.task and self.task.done():
                    self.task.result()
                await asyncio.sleep(0.002)

        await asyncio.wait_for(look(), PATIENCE)

    @contextmanager
    def meanwhile(self, term: nu.Nu) -> Iterator[asyncio.Task]:
        """``term`` as a task, cancelled at the end if it is still going."""
        self.task = task = asyncio.create_task(self.cells.run(term))
        try:
            yield task
        finally:
            self.task = None
            task.cancel()
