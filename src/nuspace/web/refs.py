"""What a window draws, as refs. :class:`Tab` names the first level of its tree, in order."""

from __future__ import annotations

from typing import ClassVar

import nu
import nustd.ui as ui
from nuspace.cell import CellsRef, RunsRef
from nuspace.page.facet import Command, Tells
from nuspace.page.refs import PagesRef
from nustd.ui.core import Changed, Emits, Write


__all__ = ["DesksRef", "MenuRef", "SidebarRef", "Tab", "ViewersRef"]


class MenuRef(ui.Ref):
    """The Recipes that ``+`` and ``/`` offer. Draws nothing."""

    _wire_type: ClassVar[str] = "Menu"

    def show(self, recipes: nu.ListArg[dict[str, object]]) -> nu.Nu:
        """Offer these, in this order.

        ``{id, title, icon, group, about, writes, is_page, is_block, docs, args}`` each, ``args``
        as in :func:`nuspace.web.signature.args`.
        """
        return Write(self, nu.Dict.of(recipes=recipes))


class PageAdded(Command):
    """Answers an add: the Page that ``token`` became, or why there is none."""

    _op = "page.added"
    _payload_fields = ("token", "page", "error")


class SidebarRef(Tells, Emits, ui.Ref):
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

    def on_move(self) -> Changed:
        """A Cell is to go into another, or elsewhere in its own: ``{cell, into, before}``, ``before`` ``""`` for last."""
        return Changed(self, "cell.move")


class AddressFound(Command):
    """Answers which Cell an address names, ``""`` for none."""

    _op = "address.found"
    _payload_fields = ("address", "cell")


class ViewersRef(Emits, ui.Ref):
    """All Cells that a window shows, wherever that is. Each is drawn at its place, in ``pages`` or in ``cells``."""

    _wire_type: ClassVar[str] = "Viewers"

    def show_missing(self, cells: nu.ListArg[str]) -> nu.Nu:
        """Say which of them are not in the space. The first time it says that the window is listened to."""
        return Write(self, nu.Dict.of(missing=cells))

    def found(self, address: nu.StrArg, cell: nu.StrArg) -> nu.Nu:
        """Answer an :meth:`on_find`."""
        return AddressFound(self, address, cell)

    def on_open(self) -> Changed:
        """What the window shows is another: ``{cells: [{cell, params}]}``, all of it, each Cell once."""
        return Changed(self, "viewers.open")

    def on_find(self) -> Changed:
        """Which Cell does an address name: ``{address}``."""
        return Changed(self, "address.find")


class DesksRef(Emits, ui.Ref):
    """The desks of the space, the same in all windows. An item is as :mod:`.items` says."""

    _wire_type: ClassVar[str] = "Desks"

    def show_order(self, desks: nu.ListArg[str]) -> nu.Nu:
        """Say which desks there are, and in which order."""
        return Write(self, nu.Dict.of(order=desks))

    def show_desk(self, id: nu.StrArg, desk: nu.DictArg[str, object] | nu.NoneArg) -> nu.Nu:
        """Say what is on one: ``{name, items: [{id, ...item}]}``, ``None`` when it is deleted."""
        return Write(self, nu.dict(nu.List.of(nu.Tuple.of(nu.Str("desk/") + id, desk))))

    def on_create(self) -> Changed:
        """A new one, last: ``{desk, name, items}``. The browser makes the ids."""
        return Changed(self, "desk.create")

    def on_rename(self) -> Changed:
        """Another name: ``{desk, name}``."""
        return Changed(self, "desk.rename")

    def on_move(self) -> Changed:
        """One is to come before another: ``{desk, before}``, ``before`` ``""`` for last."""
        return Changed(self, "desk.move")

    def on_delete(self) -> Changed:
        """One is to go: ``{desk}``."""
        return Changed(self, "desk.delete")

    def on_write(self) -> Changed:
        """Items change, on one desk or on some at once: ``{writes: [{desk, sets, deletes, order}]}``.

        ``sets`` has items by their id, and ``deletes`` and ``order`` are ids.
        """
        return Changed(self, "items.write")


class Tab(nu.Shape):
    """One window."""

    viewers = ViewersRef.slot()
    desks = DesksRef.slot()
    menu = MenuRef.slot()
    sidebar = SidebarRef.slot()
    cells = CellsRef.slot()
    runs = RunsRef.slot()
    pages = PagesRef.slot()
