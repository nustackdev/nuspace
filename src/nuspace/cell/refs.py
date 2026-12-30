"""What a window draws of Cells, as refs.

``cells`` has the rows of those that are listed, wherever that is, ``cells/<id>``
is the one that is open, and ``runs`` says how the last Run of each does.
"""

from __future__ import annotations

from typing import ClassVar

import nu
import nustd.ui as ui
from nuspace.page.facet import Command
from nustd.ui.core import Changed, Emits, Write


__all__ = ["CellRef", "CellsRef", "RunsRef"]


class CellRef(ui.Ref):
    """The place of a Cell that is shown as it is, and not as a Page."""

    _wire_type: ClassVar[str] = "Cell"


class PagesListed(Command):
    """Answers which Pages there are, some at a time."""

    _op = "pages.listed"
    _payload_fields = ("token", "pages", "after")


class CellsRef(Emits, ui.DictCollectionRef):
    """The Cells that are listed, and the one that is open: a :class:`CellRef`, by its id."""

    _wire_type: ClassVar[str] = "Cells"

    @classmethod
    def slot(cls, **props: object) -> nu.shape.Slot:
        """Declare one."""
        return super().slot(CellRef, **props)

    def show_branch(self, id: nu.StrArg, cells: nu.ListArg[str], more: nu.BoolArg) -> nu.Nu:
        """Show these as the first children of ``id``, and whether there are more. Each shows once it has its row."""
        return self._write("in/", id, nu.Dict.of(cells=cells, more=more))

    def drop_branch(self, id: nu.StrArg) -> nu.Nu:
        """Show none of what is in ``id``."""
        return self._write("in/", id, None)

    def show_row(self, id: nu.StrArg, row: nu.DictArg[str, object]) -> nu.Nu:
        """Say how a Cell that is listed looks, as :func:`~.look.row` has it."""
        return self._write("cell/", id, row)

    def show_rows(self, rows: nu.DictArg[str, dict | None]) -> nu.Nu:
        """:meth:`show_row` of several in one go, by the id of the Cell."""
        named = (
            nu.Dict(rows)
            .items()
            .iter()
            .map(lambda one: nu.Tuple.of(nu.Str("cell/") + nu.Tuple(one)[0], nu.Tuple(one)[1]))
        )
        return Write(self, nu.dict(named.to_list()))

    def _write(self, prefix: str, id: nu.StrArg, value: object) -> nu.Nu:
        return Write(self, nu.dict(nu.List.of(nu.Tuple.of(nu.Str(prefix) + id, value))))

    def on_more(self) -> Changed:
        """More children of a Cell are to show: ``{cell}``."""
        return Changed(self, "cell.more")

    def on_list_pages(self) -> Changed:
        """Which Pages can a Cell go to: ``{token, cell, after}``, ``after`` ``""`` or that of the last answer."""
        return Changed(self, "pages.list")

    def pages_listed(
        self, token: nu.StrArg, pages: nu.ListArg[dict[str, str]], after: nu.StrArg
    ) -> nu.Nu:
        """Answer it with some: ``{id, path, ...look}`` each, and with what the next ones come after, ``""`` for no more."""
        return PagesListed(self, token, pages, after)


class RunsRan(Command):
    """How the last Run of some Cells does. The browser leaves out what is older than what it has."""

    _op = "runs.ran"
    _payload_fields = ("runs",)


class RunsRef(ui.Ref):
    """How the last Run of each Cell does, by the id of the Cell."""

    _wire_type: ClassVar[str] = "Runs"

    def tell(self, runs: nu.ListArg[dict]) -> nu.Nu:
        """Tell of these: ``{cell, state, began, ended, error}`` each."""
        return RunsRan(self, runs)
