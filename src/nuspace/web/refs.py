"""What a window draws, as refs. :class:`Tab` names the first level of its tree, in order."""

from __future__ import annotations

from typing import ClassVar

import nu
import nustd.ui as ui
from nuspace.cell import CellsRef, RunsRef
from nuspace.page.facet import Command
from nuspace.page.refs import PagesRef
from nustd.ui.core import Changed, Emits, Write


__all__ = ["MenuRef", "SidebarRef", "SoloRef", "Tab"]


class MenuRef(ui.Ref):
    """The Recipes that ``+`` and ``/`` offer. Draws nothing."""

    _wire_type: ClassVar[str] = "Menu"

    def show(self, recipes: nu.ListArg[dict[str, str]]) -> nu.Nu:
        """Offer these, in this order: ``{id, title, icon, about, menu, writes}`` each."""
        return Write(self, nu.Dict.of(recipes=recipes))


class PageAdded(Command):
    """Answers an add: the Page that ``token`` became, or why there is none."""

    _op = "page.added"
    _payload_fields = ("token", "page", "error")


class SidebarRef(Emits, ui.Ref):
    """The Cells of the space as a tree. What is in it is with the :class:`~nuspace.cell.CellsRef`."""

    _wire_type: ClassVar[str] = "Sidebar"

    def show_unfolded(self, cells: nu.ListArg[str]) -> nu.Nu:
        """Say which Cells are unfolded, all of them."""
        return Write(self, nu.Dict.of(unfolded=cells))

    def added(self, token: nu.StrArg, *, page: nu.StrArg = "", error: nu.StrArg = "") -> nu.Nu:
        """Answer an add, with one of the two."""
        return PageAdded(self, token, page, error)

    def on_fold(self) -> Changed:
        """A Cell is to be unfolded or folded: ``{cell, open}``."""
        return Changed(self, "cell.fold")

    def on_add(self) -> Changed:
        """A new Page is asked for: ``{token, recipe, parent}``."""
        return Changed(self, "page.add")


class SoloRef(ui.Ref):
    """The stage, filled by one Cell."""

    _wire_type: ClassVar[str] = "Solo"

    def show(self, cell: nu.StrArg) -> nu.Nu:
        """Show this Cell, in the place it has: in ``pages`` or in ``cells``. ``""`` says that there is none to show."""
        return Write(self, nu.Dict.of(cell=cell, missing=""))

    def show_missing(self, address: nu.StrArg) -> nu.Nu:
        """Say that this address leads nowhere."""
        return Write(self, nu.Dict.of(cell="", missing=address))


class Tab(nu.Shape):
    """One window."""

    nav = ui.HistoryRef.slot()
    menu = MenuRef.slot()
    sidebar = SidebarRef.slot()
    solo = SoloRef.slot()
    cells = CellsRef.slot()
    runs = RunsRef.slot()
    pages = PagesRef.slot()
