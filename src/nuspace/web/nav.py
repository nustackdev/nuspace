"""``go``: from the address of a window to the Page that is open in it.

- ``/c/growth/release?team=a``: the Page there, with its params. When none is, the one this window knew there.
- ``/c/@<id>?team=a``: the same by id, which a rename doesn't break. Links use it.
- ``/``: the Page that was there last, else the first in the space.
"""

from __future__ import annotations

from urllib.parse import quote, unquote, urlsplit

import nu
import nustd.kv as kv
import nustd.ui as ui
from nucell.cell import Cell
from nucell.combiners import ancestors_by_class, children_by_class
from nucell.store import ROOT
from nucell_std.state import state
from nucell_std.state.refs import keys_of
from nuspace.page.params import Opened

from .refs import Tab
from .shapes import TabState


__all__ = ["go"]


@nu.host
def Asked(uri: str) -> dict[str, object]:  # noqa: N802
    """What an address names: an ``id``, a ``path``, ``home`` or nothing. And its ``params``."""
    at = urlsplit(uri)
    names = [unquote(name) for name in at.path.split("/") if name]
    asked = {"id": "", "path": "", "home": not names, "params": ui.decode_query(at.query)}
    if names[:1] == ["c"] and len(names) > 1:
        if len(names) == 2 and names[1].startswith("@"):
            asked["id"] = names[1][1:]
        else:
            asked["path"] = "/" + "/".join(names[1:])
    return asked


@nu.host
def Href(path: str, uri: str) -> str:  # noqa: N802
    """The address of the Page at ``path``, with the query and the hash of ``uri``."""
    return urlsplit(uri)._replace(path="/c" + quote(path)).geturl()


def _is_page(id: nu.StrArg) -> nu.Bool:
    """Whether it is a Page that is in the space, with something to run: of any other nothing would ever show."""
    cell = Cell.from_id(id)
    there = nu.And(cell.path().is_null().not_(), cell.spec.is_null().not_())
    return nu.And(cell.cls.fallback([]).contains("page"), there)


def _home() -> nu.Nu:
    last = state(TabState).solo.fallback("")
    pages = children_by_class(Cell.from_id(ROOT), ["page"])
    first = pages.filter(_is_page).first().fallback("")
    return nu.If(_is_page(last), last, first)


def _named(asked: nu.Dict) -> nu.Str:
    """The id of the Page that is asked for, ``""`` for none."""
    known = state(TabState).known[asked["path"]].fallback("")
    # What can't be a path is one that leads nowhere.
    at = nu.TryCatch(
        nu.Str(Cell.from_path(asked["path"])).fallback(known),
        errors=ValueError,
        catch=nu.Literal(""),
    )
    by_address = nu.If(nu.Str(asked["path"]) != "", at, asked["id"])
    found = nu.Str(nu.If(asked["home"], _home(), by_address))
    return nu.Str(kv.atomic(nu.let(lambda id: nu.If(_is_page(id), id, ""), id=found)))


def _open(page: nu.Ref, params: nu.Ref) -> nu.Nu:
    """Have this Page open with these params, and no other. What is so already is not written again."""
    kept, opened = state(TabState), state(Opened).pages
    known = kept.known[Cell.from_id(page).path()]
    above = ancestors_by_class(Cell.from_id(page), ["page"]).to_list()

    def unfold(old: nu.Ref) -> nu.Nu:
        new = nu.List(above).iter().filter(lambda id: nu.List(old).contains(id).not_())
        return kept.unfolded.set(nu.List(old) + new.to_list())

    others = nu.ForEachDo(
        keys_of(opened), lambda id: nu.IfDo(nu.Str(id) != page, opened[id].erase())
    )
    had = nu.Object(nu.Fallback(opened[page], None))
    shown = kept.solo.set(page) >> nu.let(unfold, old=kept.unfolded.fallback([]))
    return kv.atomic(
        others
        >> nu.IfDo(had != params, opened[page].set(params))
        >> nu.IfDo(known.fallback("") != page, known.set(page))
        # Only on the way in, so what is folded later stays so.
        >> nu.IfDo(kept.solo.fallback("") != page, shown)
    )


def go() -> nu.Nu:
    """Open the Page that the address of the window names, and spell the address by its path.

    When it names none the window says so, and what is open stays.
    """

    def to(uri: nu.Ref, found: nu.Ref) -> nu.Nu:
        asked = nu.Dict(found)

        def show(page: nu.Ref) -> nu.Nu:
            href = Href(kv.atomic(Cell.from_id(page).path()), uri)
            # Whoever went on meanwhile is not taken back.
            spelled = nu.IfDo(
                nu.And(nu.Str(uri) != href, nu.Str(Tab.nav) == uri), Tab.nav.replace(href)
            )
            opened = _open(page, asked["params"]) >> Tab.solo.show(page) >> spelled
            none = nu.IfDo(asked["home"], Tab.solo.show(""), Tab.solo.show_missing(uri))
            return nu.IfDo(nu.Str(page) != "", opened, none)

        return nu.let(show, page=_named(asked))

    return nu.let(lambda uri: nu.let(lambda asked: to(uri, asked), asked=Asked(uri)), uri=Tab.nav)
