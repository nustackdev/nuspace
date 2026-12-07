"""``nuspace.web``: the ops over the web device's stores, Web and Conn.

Web says how each plane shows, what was opened lately and which plane
fills each role (the desk ops are :mod:`.desks.ops`). Conn (cleared when
web starts) holds the open tabs: each one's panes in order, by their own
ids, each pane's plane and params, the run nav keeps for it and its restart
token, and the sidebar branches it has open. The browser turns clicks into these ops; nav runs
what the panes show.

Every op is a bare term the caller brackets, as the core ops are:
``nuspace.atomic(...)`` in code without flows. Each writes one store, Web or
Conn, and may read Space to check a plane. One wrapper brackets itself:
:func:`restart_cell`, which writes Space or Conn as the pane's run says.
Writes raise when they cannot do what they say (:mod:`nuspace.errors`);
reads that may find nothing give NULL or a default.

A cell on a web pane reads its own params and draws links::

    import nuspace.web as web

    movie = web.params()["id"]
    nu.Reconcile(web.on_params(), draw(web.params()))
    nuspace.atomic(web.link(row.link, movie_plane, params={"id": 42}))

A pane's URL is its plane with its params as the query, ``/movie?id=42``
(:func:`href`). A link a cell draws to it is a real link: a click opens it
where the cell is, Cmd+click in a browser tab.

Safe for a worker to import: it pulls in no server.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nustd.ui
from nu.lang import UNSET, Unset
from nuspace.cell import Cell
from nuspace.errors import Exists, Missing, Refused
from nuspace.kernel.here import Here
from nuspace.ops import execs
from nuspace.ops.brackets import atomic
from nuspace.ops.node import children as nuspace_children
from nuspace.ops.node import exists
from nuspace.ops.run import chain_term
from nuspace.shapes.node import CELL, ROOT, UNTITLED
from nuspace.shapes.space import Space
from nuspace.utils import MintId
from nuspace.utils.checks import a_plane, node_known, node_live, not_root
from nuspace.utils.tree import chain_of, entry, parent_of, path_of

from .interactions import CELL_URL, Href, LinkIcon, Unquote
from .shapes import (
    RECENTS_CAP,
    ROLES,
    VIEWER_INSPECTOR,
    VIEWER_WEB,
    WIDTH,
    WIDTHS,
    Conn,
    Web,
)


if TYPE_CHECKING:
    from nustd.ui.core import Ref


__all__ = [
    "close_tab",
    "collapse",
    "created",
    "expand",
    "href",
    "link",
    "on_params",
    "open_tab",
    "pane_id",
    "params",
    "path",
    "plane_link",
    "resolve",
    "restart_cell",
    "restart_pane",
    "reveal",
    "set_pane_params",
    "set_panes",
    "set_role",
    "set_view",
    "view",
    "viewer_of",
    "visit",
]


_tabs = Conn.connections

#: What cell runs :func:`restart_cell` adds are recorded as ``by``.
_BY = "web"


def _plane_live(plane: nu.StrArg) -> nu.Nu:
    """The plane is in the space: a node, a container, not removed. Reads Space.

    Raises:
        Missing: No plane with that id.
        Removed: It is removed.
        Refused: It is a cell.
    """
    return a_plane(plane)


def _tab_known(sid: nu.StrArg) -> nu.Nu:
    """The tab has a row.

    Raises:
        Missing: No tab with that id.
    """
    return nu.RaiseIf(_tabs.contains(sid).not_(), "no tab ", sid, exc_cls=Missing)


def _pane_known(sid: nu.StrArg, pane: nu.StrArg) -> nu.Nu:
    """The tab has the pane.

    Raises:
        Missing: No such tab, or no pane by that id in it.
    """
    panes = _tabs[sid].panes
    return _tab_known(sid) >> nu.RaiseIf(
        panes.contains(pane).not_(), "tab ", sid, " has no pane ", pane, exc_cls=Missing
    )


# --- Views -------------------------------------------------------------------------------


def view(plane: nu.StrArg) -> nu.Dict:
    """How a plane shows: ``{editable, width}``, its ``Web.views`` row over the defaults. A read.

    ``editable`` defaults to true, false for a system plane; ``width`` to
    :data:`~nuspace.web.shapes.WIDTH`. Never raises: a plane with no node
    reads the defaults of a plane that is not system. Cost: O(1), 3 reads.
    """
    row = Web.views[plane]
    system = nu.Bool(Space.nodes[plane].system.fallback(False))
    return nu.Dict.of(
        editable=row.editable.fallback(system.not_()),
        width=row.width.fallback(WIDTH),
    )


def set_view(
    plane: nu.StrArg,
    *,
    layout: nu.ListArg[dict] | Unset = UNSET,
    editable: nu.BoolArg | Unset = UNSET,
    width: nu.StrArg | Unset = UNSET,
) -> nu.Nu:
    """Set how a plane shows on the web, only what is given: its ``Web.views`` row.

    Every plane shows on the web; this changes how. ``layout`` is written
    as ``web.layout.set`` writes it: checked on the shape, reconciled with
    the plane's cells. Cost: O(1) for the flags, O(rows + cells) with a
    layout.

    Args:
        plane: The plane.
        layout: Its cells' arrangement, rows of cells and strips.
        editable: Its cells can be edited in the browser.
        width: How wide its content runs in a pane, at most: ``doc``,
            ``board`` or ``full`` (:data:`~nuspace.web.shapes.WIDTHS`).

    Raises:
        Missing: No plane with that id.
        Removed: It is removed.
        Refused: It is a cell, not a width, or ``rows`` off the shape.
    """
    row = Web.views[plane]
    term = _plane_live(plane)
    if editable is not UNSET:
        term = term >> row.editable.set(editable)
    if width is not UNSET:
        term = term >> _width_ok(width) >> row.width.set(width)
    if layout is not UNSET:
        from .layout.ops import set as set_layout  # layout reads this module's shapes

        term = term >> set_layout(plane, layout)
    return term


def _width_ok(width: nu.StrArg) -> nu.Nu:
    """``width`` is one of :data:`~nuspace.web.shapes.WIDTHS`.

    Raises:
        Refused: It is not.
    """
    known = nu.List.of(*WIDTHS).contains(width)
    return nu.RaiseIf(
        known.not_(), "a width is ", ", ".join(WIDTHS), ", not ", width, exc_cls=Refused
    )


def _draws(node: nu.StrArg) -> nu.Bool:
    """Whether a node's prog draws: ``"ui"`` among its ``fabrics``. 1 read."""
    return nu.Bool(nu.List(Space.nodes[node].fabrics.fallback([])).contains("ui"))


def viewer_of(plane: nu.StrArg) -> nu.Str:
    """Which viewer draws a plane in a pane: ``web`` or ``inspector``. A read, never raises.

    ``Node.fabrics`` picks: the web viewer when the plane's prog or one of
    its live cells' progs draws (``"ui"`` among its fabrics), or when it has
    no cell yet (nothing to inspect, and the web viewer is where a first
    cell is added); the inspector otherwise, a plane whose cells all run
    without ui. A web-viewer pane owns a run (nav), an inspector pane runs
    nothing. Cost: O(the plane's entries), one read a cell.
    """
    kids = nu.List(nuspace_children(plane))
    cells = kids.iter().filter(lambda n: Space.nodes[nu.Str(n)].kind == CELL).to_list()
    drawn = nu.List(cells).iter().filter(lambda n: _draws(nu.Str(n))).to_list()
    web = _draws(plane).or_(nu.List(cells).len() == 0).or_(nu.List(drawn).len() > 0)
    return nu.Str(nu.If(web, VIEWER_WEB, VIEWER_INSPECTOR))


# --- Recents ------------------------------------------------------------------------------


def _recent(chain: nu.Nu) -> nu.Bool:
    """Whether a visit to the plane ``chain`` ends on is kept: not system, its name not dot-led."""
    ids = nu.List(chain)
    node = nu.Str(ids[-1])
    name = entry(ids[-2], node).name.fallback("")
    system = nu.Bool(Space.nodes[node].system.fallback(False))
    return system.not_().and_(nu.Str(name).startswith(".").not_())


def visit(plane: Cell) -> nu.Nu:
    """Move a plane to the front of ``Web.recents``, as its cell chain. Past :data:`RECENTS_CAP` the oldest drops.

    The chain through the entry ``plane`` reaches (``Cell.from_id(id)``:
    its canonical one). A system plane, or one whose name starts with
    ``.``, is not kept. Cost: O(depth + recents), a list of at most :data:`RECENTS_CAP`.

    Raises:
        Missing: No plane with that id.
        Removed: It is removed.
        Refused: It is a cell, or root.
    """
    recents = Web.recents

    def moved(held: nu.ObjectRef) -> nu.Nu:
        ids = nu.List(held)
        kept = nu.List(
            nu.List(recents.fallback([]))
            .iter()
            .filter(lambda c: nu.Str(nu.List(c)[-1]) != nu.Str(ids[-1]))
            .to_list()
        )
        listed = (nu.List.of(ids) + kept)[:RECENTS_CAP]
        return nu.IfDo(_recent(ids), recents.set(listed))

    def checked(node: nu.ObjectRef, chain: nu.ObjectRef) -> nu.Nu:
        return _plane_live(nu.Str(node)) >> not_root(nu.Str(node), "visit") >> moved(chain)

    return nu.let(checked, node=plane.id, chain=chain_term(plane))


# --- Roles ------------------------------------------------------------------------------


def set_role(role: nu.StrArg, plane: nu.StrArg) -> nu.Nu:
    """Set or change the plane a role resolves to. There is no remove. Cost: O(1), 1 key.

    Reads Space to check the plane. A removed plane is not refused yet.

    Raises:
        Refused: ``role`` is none of :data:`~.shapes.ROLES`.
        Missing: No plane with that id.
    """
    known = nu.List.of(*ROLES).contains(role)
    return (
        nu.RaiseIf(
            known.not_(), "no role ", role, ", the roles are ", ", ".join(ROLES), exc_cls=Refused
        )
        >> node_known(plane, "plane")
        >> Web.roles.set_item(role, plane)
    )


# --- Tabs and panes -------------------------------------------------------------------------


def open_tab(sid: nu.StrArg) -> nu.Nu:
    """A browser tab connected: its ``Conn.connections[sid]`` row, no panes. Cost: O(1), 5 keys.

    Raises:
        Exists: A tab with that id is open.
    """
    row = _tabs[sid]
    return (
        nu.RaiseIf(_tabs.contains(sid), "tab ", sid, " is open already", exc_cls=Exists)
        >> row.order.set(nu.List.create())
        >> row.panes.set(nu.Dict.create())
        >> row.expanded.set(nu.Dict.create())
        >> row.created.set(nu.Dict.create())
    )


def created(sid: nu.StrArg, token: nu.StrArg, id: nu.StrArg, name: nu.StrArg) -> nu.Nu:
    """What a create sent with ``token`` made, kept on the tab: ``created[token] = {id, name}``. O(1)."""
    made = _tabs[sid].created[token]
    return made.id.set(id) >> made.name.set(name)


def close_tab(sid: nu.StrArg) -> nu.Nu:
    """The tab went away: its row and panes deleted, a real delete. nav stops their runs.

    Cost: O(its panes).

    Raises:
        Missing: No tab with that id.
    """
    return _tab_known(sid) >> _tabs.del_item(sid)


def _pane(sid: nu.StrArg, pane: nu.StrArg, plane: nu.StrArg) -> nu.Nu:
    """A new pane on ``plane``: no params, no run yet, no restart asked, a fresh ``opened`` token."""
    row = _tabs[sid].panes[pane]
    return (
        row.plane.set(plane)
        >> row.params.set({})
        >> row.run.set("")
        >> row.restart.set("")
        >> row.opened.set(MintId("po"))
    )


def set_panes(sid: nu.StrArg, order: nu.ListArg[str], planes: nu.DictArg[str, str]) -> nu.Nu:
    """The tab's panes, left to right, rewritten whole as the browser sends them.

    ``order`` is the pane ids, ``planes`` the plane each one shows. A pane
    new to the list gets its row (nav starts its run once its plane is
    there and draws through the web viewer); one left out loses it (nav
    stops its run). A pane listed with another plane than it had is a new
    pane on that plane. Reordering touches the order only. One plane may
    show in several panes. A plane not in the space or removed gets its
    pane all the same: the viewer tells it why there is nothing to draw,
    and a tab never gets stuck on a plane another tab removed. Cost: O(its
    panes).

    Raises:
        Missing: No tab with that id, or the space's root listed new.
        Refused: A pane listed twice, an empty pane or plane id, or a pane
            with no plane.
    """
    row = _tabs[sid]
    wanted = nu.List(order)
    shown = nu.Dict(planes)

    def rewrite(held: nu.ObjectRef) -> nu.Nu:
        before = nu.List(held)

        def opened(at: nu.Nu) -> nu.Nu:
            pane = nu.Str(at)
            plane = nu.Str(shown.get_item(pane, ""))
            had = before.contains(pane).and_(row.panes[pane].plane.fallback("") == plane)
            fresh = (
                nu.RaiseIf(pane == "", "an empty pane id", exc_cls=Refused)
                >> nu.RaiseIf(plane == "", "pane ", pane, " shows no plane", exc_cls=Refused)
                >> nu.RaiseIf(plane == ROOT, "no plane ", plane, exc_cls=Missing)
                >> _pane(sid, pane, plane)
            )
            return nu.IfDo(had.not_(), fresh)

        def closed(at: nu.Nu) -> nu.Nu:
            pane = nu.Str(at)
            return nu.IfDo(wanted.contains(pane).not_(), row.panes.del_item(pane, missing_ok=True))

        twice = nu.Int(nu.Count(nu.Unique(nu.Iter(wanted)))) != wanted.len()
        return (
            nu.RaiseIf(twice, "a pane listed twice in tab ", sid, exc_cls=Refused)
            >> nu.ForEachDo(before, closed)
            >> nu.ForEachDo(wanted, opened)
            >> row.order.set(wanted)
        )

    return _tab_known(sid) >> nu.let(rewrite, held=nu.list(row.order))


def set_pane_params(sid: nu.StrArg, pane: nu.StrArg, params: nu.DictArg[str, str]) -> nu.Nu:
    """Set the params a pane's cells read, eg a selected row. Its run keeps going. Cost: O(1), 1 key.

    Writes that one pane, never the order. Values are str.

    Raises:
        Missing: No such tab, or no pane by that id in it.
    """
    return _pane_known(sid, pane) >> _tabs[sid].panes[pane].params.set(params)


def restart_pane(sid: nu.StrArg, pane: nu.StrArg) -> nu.Nu:
    """Ask nav to restart a pane's run: a new restart token. Cost: O(1), 1 key.

    nav stops the pane's run, if it is live, and adds a fresh one.

    Raises:
        Missing: No such tab, or no pane by that id in it.
    """
    token = _tabs[sid].panes[pane].restart
    return _pane_known(sid, pane) >> token.set(MintId("rs"))


def restart_cell(sid: nu.StrArg, pane: nu.StrArg, cell: nu.StrArg) -> nu.Nu:
    """Run one cell again in a tab's pane: its exec restarted in the pane's live run.

    The pane's run (the one nav keeps for it), when it is live: the cell's
    restart token is bumped (``nuspace.execs.restart``), so the plane's
    prog cancels the cell's current attempt and starts a new one, ``by``
    nobody but the prog; the other cells run on, the run stays. A run not
    started yet starts every cell anyway. Another pane on the same plane
    has its own run, untouched.

    When the pane has no live run (none recorded yet, or it ended), it falls
    back to :func:`restart_pane`: nav runs the whole plane again. With none
    recorded yet that means nav stops the run it is starting and adds a
    fresh one: one extra start, harmless. The user asked for a run here,
    so a run is asked for whatever nav is doing.

    A wrapper, not a bare op: it brackets itself, run it on its own. The
    restart is a Space commit, the fallback a Conn one, so the check and
    the restart land in one Space commit, and only when that one finds no
    live run does the Conn commit follow. Cost: O(1), a few reads and 3
    keys in one commit.

    Raises:
        Missing: No cell with that id, no pane by that id in the tab, or
            the cell is not on the pane's plane.
        Removed: The cell is removed.
    """
    run = nu.Str(_tabs[sid].panes[pane].run.fallback(""))
    row = Space.runs[run]
    going = nu.Bool(nu.If(run == "", False, row.ended_at.exists().not_()))
    again = execs.restart(run, cell)
    plane = nu.Str(_tabs[sid].panes[pane].plane.fallback(""))
    kids = Space.entries[plane].children
    on_plane = nu.Bool(nu.If(Space.entries.contains(plane), kids.contains(cell), False))
    mine = nu.RaiseIf(
        on_plane.not_(), "cell ", cell, " is not on the pane's plane ", plane, exc_cls=Missing
    )

    def decided(done: nu.ObjectRef) -> nu.Nu:
        in_run = (
            node_live(cell)
            >> _pane_known(sid, pane)
            >> mine
            >> nu.IfDo(going, again >> done.set(True))
        )
        fallback = nu.IfDo(nu.Bool(done).not_(), atomic(restart_pane(sid, pane)))
        return atomic(in_run) >> fallback

    return nu.let(decided, done=False)


def expand(sid: nu.StrArg, plane: nu.StrArg) -> nu.Nu:
    """Open a branch in the tab's sidebar, so its children load. Already open, a no-op.

    Cost: O(1), 1 key.

    Raises:
        Missing: No tab with that id.
    """
    return _tab_known(sid) >> _tabs[sid].expanded.set_item(plane, True)


class _Up(nu.Shape):
    """A climb up the tree: the plane it stands on."""

    at = nu.StrRef.slot()


def reveal(sid: nu.StrArg, plane: nu.StrArg) -> nu.Nu:
    """Open every branch above ``plane`` in the tab's sidebar, so its row ships in the tree.

    Climbs each plane's one parent up to root, root left out, and opens
    each one like :func:`expand`. The plane's own branch stays as it is. A top level
    plane, or no plane, opens nothing. Cost: O(depth), one read and one key
    a level.

    Raises:
        Missing: No tab with that id.
    """
    at = _Up.at
    step = _tabs[sid].expanded.set_item(at, True) >> at.set(parent_of(at))
    climb = nu.WhileDo((at != "").and_(at != ROOT), step)
    return _tab_known(sid) >> nu.let(_Up, climb, at=parent_of(plane))


def collapse(sid: nu.StrArg, plane: nu.StrArg) -> nu.Nu:
    """Close a branch in the tab's sidebar. Already closed, a no-op. Cost: O(1), 1 key.

    Raises:
        Missing: No tab with that id.
    """
    return _tab_known(sid) >> _tabs[sid].expanded.del_item(plane, missing_ok=True)


# --- What a cell on a pane reads ----------------------------------------------------------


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
