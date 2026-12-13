"""What a cell on a web pane reads, and the links it draws: its params, its pane, links to planes.

A cell on a web pane reads its own params and draws links::

    import nuspace.web as web

    movie = web.params()["id"]
    nu.Reconcile(web.on_params(), draw(web.params()))
    nuspace.atomic(web.link(row.link, movie_plane, params={"id": 42}))

A pane's URL is its plane with its params as the query, ``/movie?id=42``
(:func:`href`). A link a cell draws to it is a real link: a click opens it
where the cell is, Cmd+click in a browser tab.

Reads are bare terms the caller brackets (``nuspace.atomic(...)``). Reads
that may find nothing give NULL or a default.

Safe for a worker to import: it pulls in no server.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nustd.ui
from nu.lang import UNSET, Unset
from nuspace.cell import Cell
from nuspace.errors import Missing
from nuspace.kernel.here import Here
from nuspace.ops.node import exists
from nuspace.shapes.node import UNTITLED
from nuspace.shapes.space import Space
from nuspace.utils.tree import chain_of, entry, parent_of, path_of

from ..shapes import Conn
from .urls import CELL_URL, Href, LinkIcon, Unquote


if TYPE_CHECKING:
    from nustd.ui.core import Ref


__all__ = [
    "href",
    "link",
    "on_params",
    "pane_id",
    "params",
    "path",
    "plane_link",
    "resolve",
]


_tabs = Conn.connections


def _web_env(field: nu.StrArg) -> nu.Str:
    """One field of the running cell's ``env["web"]``, ``""`` when its run is on no tab."""
    web = nu.Dict(Here.env).get_item("web", {})
    return nu.Str(nu.Dict(web).get_item(field, ""))


def _sid() -> nu.Str:
    """The tab the running cell's run draws on, ``""`` for a run on no tab: ``env["web"]["sid"]``."""
    return _web_env("sid")


def pane_id() -> nu.Str:
    """The pane the running cell's run draws in, ``""`` for a run on no tab: ``env["web"]["pane"]``.

    A read of the run's env, no store. Two panes on one plane are two runs,
    each with its own pane id, so their cells never reach each other's.

    Raises:
        LookupError: Read outside a cell run, where no Here is bound.
    """
    return _web_env("pane")


def params() -> nu.Dict:
    """The running cell's pane params, ``{}`` for none or a run on no tab. Values are str. A read.

    In a cell run on a web pane: ``Conn.connections[sid].panes[pane].params``,
    the tab and the pane read off the run's ``env["web"]``. Params are data:
    a pane moving to other params runs nothing again; :func:`on_params` says
    when they move. Bracket it with ``nuspace.atomic``. Cost: O(1), 1 read.

    Raises:
        LookupError: Read outside a cell run, where no Here is bound.
    """
    return nu.Dict(_tabs[_sid()].panes[pane_id()].params.fallback({}))


def on_params() -> nu.Nu:
    """A watch on the running cell's pane params. Read :func:`params` again when it fires.

    A subscription for ``nu.Reconcile`` and the like. One kv subscription.

    Raises:
        LookupError: Built into a term run outside a cell run.
    """
    return _tabs[_sid()].panes[pane_id()].params.on_change()


def href(plane: nu.StrArg, params: nu.DictArg[str, object] | Unset = UNSET) -> nu.Str:
    """A plane's permalink: ``/c/@<id>``, or ``/c/@<id>?<params>``. Encoded the way the browser does.

    By id, so a link survives renames and moves; the browser's address bar
    shows the plane's path once it opens. The query is
    ``nustd.ui.encode_query``'s: a None value drops its key. A read of
    nothing: no store is touched.
    """
    return nu.Str(Href(plane, nu.Dict.create() if params is UNSET else params))


def path(cell: nu.StrArg) -> nu.Str:
    """A cell's path, its canonical one (a plane's one, a linked cell's oldest live entry): what the address bar shows.

    ``/`` for root. Turn it into a URL with ``web.interactions.path_url``.
    Cost: O(depth).

    Raises:
        Missing: No cell with that id, or one in no plane.
    """
    return path_of(chain_of(cell))


def resolve(url: nu.StrArg) -> nu.Str:
    """The id a ``/c/`` URL names, ``""`` when it names nothing. A read, never raises.

    The cell grammar behind a route: ``/c`` and the query are dropped, the
    rest is a cell path. ``/c/team/notes`` is ``/team/notes``, ``/c/@x/notes``
    is ``/@x/notes`` (an anchor resets, so from ``x``). A name missing on
    the way, a removed entry or a malformed path gives ``""``. Cost: as
    ``nuspace.cell.exists``, O(depth).
    """
    route = nu.Str(Unquote(nu.Str(nu.Str(url).split("?")[0]).removeprefix(CELL_URL.rstrip("/"))))
    cell = Cell.from_path(route)
    found = nu.If(exists(cell), cell.id, "")
    return nu.Str(nu.TryCatch(found, errors=(Missing, ValueError), catch=lambda _: nu.Literal("")))


def plane_link(plane: nu.StrArg, params: nu.DictArg[str, object] | Unset = UNSET) -> nu.Dict:
    """A plane as a link shows it: ``{id, title, icon, href}``. Never raises at run time.

    The value a ``PageLinkRef`` table cell takes, and what :func:`link`
    draws; ``href`` is its permalink (:func:`href`). The title is the
    plane's name (its canonical entry's), else ``Untitled``; the icon is its
    ``icon`` as a full scheme string, ``gricon:<seed of its id>`` when it
    has none. Reads Space: bracket it with ``nuspace.atomic``. Cost:
    O(links), a few reads.
    """
    name = entry(parent_of(plane), plane).name.fallback("")
    return nu.Dict.of(
        id=plane,
        title=nu.Str(nu.If(name == "", UNTITLED, name)),
        icon=nu.Str(LinkIcon(Space.nodes[plane].icon.fallback(""), plane)),
        href=href(plane, params),
    )


def link(
    ref: Ref,
    plane: nu.StrArg,
    *,
    params: nu.DictArg[str, object] | Unset = UNSET,
    label: nu.StrArg | Unset = UNSET,
    description: nu.StrArg | Unset = UNSET,
) -> nu.Nu:
    """Draw a link to ``plane`` on ``ref``, titled and marked off the store. Never raises at run time.

    ``ref`` is a ``PageLinkRef`` (href, title, icon, and ``description``
    when given) or a ``LinkRef`` (href, and the title as its label). The
    href is the plane's permalink, so the link survives renames. The
    title is the plane's name, else ``Untitled``, so a link to a plane not in
    the space still draws; the icon is its ``icon``, its gricon for none. ``label`` stands
    in for the title. Reads Space: bracket it with ``nuspace.atomic``.
    Cost: O(1), 3 reads.

    Raises:
        TypeError: ``ref`` is neither, at build.
    """
    shown = plane_link(plane, params)
    title = nu.Str(shown["title"]) if label is UNSET else nu.Str(label)
    if isinstance(ref, nustd.ui.PageLinkRef):
        extra = {} if description is UNSET else {"description": description}
        return ref.set(href=shown["href"], title=title, icon=shown["icon"], **extra)
    if isinstance(ref, nustd.ui.LinkRef):
        return ref.set(href=shown["href"], label=title)
    msg = f"link draws on a PageLinkRef or a LinkRef, not {type(ref).__name__}"
    raise TypeError(msg)
