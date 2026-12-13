"""The ops over Conn: the open tabs, their panes and sidebar folds.

Conn (cleared when web starts) holds the open tabs: each one's panes in
order, by their own ids, each pane's plane and params, the run nav keeps for
it and its restart token, and the sidebar branches it has open. The browser
turns clicks into these ops; nav runs what the panes show. The ops over Web
are :mod:`.web`.

Every op is a bare term the caller brackets, as the core ops are:
``nuspace.atomic(...)`` in code without flows. Each writes Conn and may read
Space to check a plane. One wrapper brackets itself: :func:`restart_cell`,
which writes Space or Conn as the pane's run says. Writes raise when they
cannot do what they say (:mod:`nuspace.errors`); reads that may find nothing
give NULL or a default. What a cell on a pane reads, and the links it
draws, are :mod:`.links`.

Safe for a worker to import: it pulls in no server.
"""

from __future__ import annotations

import nu
from nuspace.errors import Exists, Missing, Refused
from nuspace.ops import execs
from nuspace.ops.brackets import atomic
from nuspace.shapes.node import ROOT
from nuspace.shapes.space import Space
from nuspace.utils import MintId
from nuspace.utils.checks import node_live
from nuspace.utils.tree import parent_of

from ..shapes import Conn


__all__ = [
    "close_tab",
    "collapse",
    "created",
    "expand",
    "open_tab",
    "restart_cell",
    "restart_pane",
    "reveal",
    "set_pane_params",
    "set_panes",
]


_tabs = Conn.connections

#: What cell runs :func:`restart_cell` adds are recorded as ``by``.
_BY = "web"


def _tab_known(sid: nu.StrArg) -> nu.Nu:
    """The tab has a row.

    Raises:
        Missing: No tab with that id.
    """
    return nu.Ensure(_tabs.contains(sid), "no tab ", sid, exc_cls=Missing)


def _pane_known(sid: nu.StrArg, pane: nu.StrArg) -> nu.Nu:
    """The tab has the pane.

    Raises:
        Missing: No such tab, or no pane by that id in it.
    """
    panes = _tabs[sid].panes
    return _tab_known(sid) >> nu.Ensure(
        panes.contains(pane), "tab ", sid, " has no pane ", pane, exc_cls=Missing
    )


# --- Tabs and panes -------------------------------------------------------------------------


def open_tab(sid: nu.StrArg) -> nu.Nu:
    """A browser tab connected: its ``Conn.connections[sid]`` row, no panes. Cost: O(1), 5 keys.

    Raises:
        Exists: A tab with that id is open.
    """
    row = _tabs[sid]
    return (
        nu.Reject(_tabs.contains(sid), "tab ", sid, " is open already", exc_cls=Exists)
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
                nu.Reject(pane == "", "an empty pane id", exc_cls=Refused)
                >> nu.Reject(plane == "", "pane ", pane, " shows no plane", exc_cls=Refused)
                >> nu.Reject(plane == ROOT, "no plane ", plane, exc_cls=Missing)
                >> _pane(sid, pane, plane)
            )
            return nu.IfDo(had.not_(), fresh)

        def closed(at: nu.Nu) -> nu.Nu:
            pane = nu.Str(at)
            return nu.IfDo(wanted.contains(pane).not_(), row.panes.del_item(pane, missing_ok=True))

        twice = nu.Int(nu.Count(nu.Unique(nu.Iter(wanted)))) != wanted.len()
        return (
            nu.Reject(twice, "a pane listed twice in tab ", sid, exc_cls=Refused)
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
    mine = nu.Ensure(
        on_plane, "cell ", cell, " is not on the pane's plane ", plane, exc_cls=Missing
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
