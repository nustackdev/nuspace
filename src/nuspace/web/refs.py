"""What a window draws, as refs. :class:`Tab` names the first level of its tree, in order."""

from __future__ import annotations

from typing import ClassVar

import nu
import nustd.ui as ui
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
    """The Pages as a tree, as far as it is unfolded."""

    _wire_type: ClassVar[str] = "Sidebar"

    def show_branch(self, id: nu.StrArg, looks: nu.ListArg[tuple[str, dict]]) -> nu.Nu:
        """Show these Pages directly in ``id``, each by its id with ``{name, icon}``."""
        pages = nu.List(looks).iter().map(lambda one: nu.Tuple(one)[0]).to_list()
        rows = nu.List(looks).iter().map(_row).to_list()
        return Write(self, nu.dict(nu.List.of(nu.Tuple.of(_branch(id), pages)) + rows))

    def drop_branch(self, id: nu.StrArg) -> nu.Nu:
        """Show none of what is in ``id``: it is folded."""
        return Write(self, nu.dict(nu.List.of(nu.Tuple.of(_branch(id), None))))

    def show_unfolded(self, pages: nu.ListArg[str]) -> nu.Nu:
        """Say which Pages are unfolded, all of them."""
        return Write(self, nu.Dict.of(unfolded=pages))

    def added(self, token: nu.StrArg, *, page: nu.StrArg = "", error: nu.StrArg = "") -> nu.Nu:
        """Answer an add, with one of the two."""
        return PageAdded(self, token, page, error)

    def on_fold(self) -> Changed:
        """A Page is to be unfolded or folded: ``{page, open}``."""
        return Changed(self, "page.fold")

    def on_add(self) -> Changed:
        """A new Page is asked for: ``{token, recipe, parent}``."""
        return Changed(self, "page.add")


def _branch(id: nu.StrArg) -> nu.Str:
    return nu.Str("in/") + id


def _row(one: nu.Ref) -> nu.Nu:
    page = nu.Tuple(one)
    return nu.Tuple.of(nu.Str("page/") + page[0], page[1])


class SoloRef(ui.Ref):
    """The stage, filled by one Page."""

    _wire_type: ClassVar[str] = "Solo"

    def show(self, page: nu.StrArg) -> nu.Nu:
        """Show this Page. ``""`` says that there are none."""
        return Write(self, nu.Dict.of(page=page, missing=""))

    def show_missing(self, address: nu.StrArg) -> nu.Nu:
        """Say that this address leads nowhere."""
        return Write(self, nu.Dict.of(page="", missing=address))


class Tab(nu.Shape):
    """One window."""

    nav = ui.HistoryRef.slot()
    menu = MenuRef.slot()
    sidebar = SidebarRef.slot()
    solo = SoloRef.slot()
    pages = PagesRef.slot()
