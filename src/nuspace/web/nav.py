"""``go``: from the address of a window to the Cell that is open in it.

- ``/c/growth/release?team=a``: the Cell there, a Page with its params. When none is, the one
  this window knew there.
- ``/c/@<id>?team=a``: the same by id, which a rename doesn't break. Links use it.
- ``/``: the Cell that was there last, else the first Page among the first Cells of the space.

A Page runs, and any other Cell is shown as it is. That is decided here and only
here, again each time the address, the Cell or what is above it changes.
"""

from __future__ import annotations

from urllib.parse import quote, unquote, urlsplit

import nu
import nustd.kv as kv
import nustd.ui as ui
from nucell.cell import Cell
from nucell.store import ROOT
from nucell_std.state import state
from nucell_std.state.refs import keys_of
from nuspace.cell import STEP, first_children
from nuspace.page import is_page
from nuspace.page.params import Opened

from .refs import Tab
from .shapes import TabState


__all__ = ["go"]


@nu.host
def _Asked(uri: str) -> dict[str, object]:  # noqa: N802
    """What an address names: an ``id``, a ``path``, ``home`` or nothing. And its ``params``."""
    at = urlsplit(uri)
    names = [unquote(name) for name in at.path.split("/") if name]
    asked = {"id": "", "path": "", "home": not names, "params": ui.decode_query(at.query)}
    if names[:1] == ["c"]:
        if len(names) == 2 and names[1].startswith("@"):
            asked["id"] = names[1][1:]
        else:
            asked["path"] = "/" + "/".join(names[1:])
    return asked


@nu.host
def _Href(path: str, uri: str) -> str:  # noqa: N802
    """The address of the Cell at ``path``, with the query and the hash of ``uri``."""
    return urlsplit(uri)._replace(path="/c" + quote(path)).geturl()


def _in_space(id: nu.StrArg) -> nu.Bool:
    return Cell.from_id(id).path().is_null().not_()


def _home() -> nu.Nu:
    last = state(TabState).solo.fallback("")
    pages = first_children(ROOT, STEP).iter().filter(lambda id: is_page(Cell.from_id(id)))
    return nu.If(_in_space(last), last, pages.first(""))


def _named(asked: nu.Dict) -> nu.Str:
    """The id of the Cell that is asked for, ``""`` for none."""
    known = state(TabState).known[asked["path"]].fallback("")
    # What can't be a path is one that leads nowhere.
    at = nu.TryCatch(
        nu.Str(Cell.from_path(asked["path"])).fallback(known),
        errors=ValueError,
        catch=nu.Literal(""),
    )
    by_address = nu.If(nu.Str(asked["path"]) != "", at, asked["id"])
    found = nu.Str(nu.If(asked["home"], _home(), by_address))
    return nu.Str(kv.atomic(nu.let(lambda id: nu.If(_in_space(id), id, ""), id=found)))


def _open(id: nu.Ref, params: nu.Ref) -> nu.Nu:
    """Have this Cell open and no other, a Page with these params. What is so already is not written again."""
    kept, opened, cell = state(TabState), state(Opened).pages, Cell.from_id(id)
    known = kept.known[cell.path()]
    above = cell.ancestors().exclude(lambda one: one.id == ROOT).to_list()

    def unfold(old: nu.Ref) -> nu.Nu:
        new = nu.List(above).iter().filter(lambda id: nu.List(old).contains(id).not_())
        return kept.unfolded.set(nu.List(old) + new.to_list())

    def close(but: nu.StrArg) -> nu.Nu:
        return nu.ForEachDo(
            keys_of(opened), lambda page: nu.IfDo(nu.Str(page) != but, opened[page].erase())
        )

    had = nu.Object(nu.Fallback(opened[id], None))
    run = close(id) >> nu.IfDo(had != params, opened[id].set(params))
    shown = kept.solo.set(id) >> nu.let(unfold, old=kept.unfolded.fallback([]))
    return kv.atomic(
        nu.IfDo(is_page(cell), run, close(""))
        >> nu.IfDo(known.fallback("") != id, known.set(id))
        # Only on the way in, so what is folded later stays so.
        >> nu.IfDo(kept.solo.fallback("") != id, shown)
    )


def go() -> nu.Nu:
    """Open the Cell that the address of the window names, and spell the address by its path.

    When it names none the window says so, and what is open stays.
    """

    def to(uri: nu.Ref, found: nu.Ref) -> nu.Nu:
        asked = nu.Dict(found)

        def show(id: nu.Ref) -> nu.Nu:
            href = _Href(kv.atomic(Cell.from_id(id).path()), uri)
            # Whoever went on meanwhile is not taken back.
            spelled = nu.IfDo(
                nu.And(nu.Str(uri) != href, nu.Str(Tab.nav) == uri), Tab.nav.replace(href)
            )
            opened = _open(id, asked["params"]) >> Tab.solo.show(id) >> spelled
            none = nu.IfDo(asked["home"], Tab.solo.show(""), Tab.solo.show_missing(uri))
            return nu.IfDo(nu.Str(id) != "", opened, none)

        return nu.let(show, id=_named(asked))

    return nu.let(lambda uri: nu.let(lambda asked: to(uri, asked), asked=_Asked(uri)), uri=Tab.nav)
