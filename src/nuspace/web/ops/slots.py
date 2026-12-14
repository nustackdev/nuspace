"""The ops over Conn: the open tabs, their slots and sidebar folds.

Conn (cleared when web starts) holds the open tabs: each one's slots in
order, by their own ids, each slot's plane, params and viewer override, the
run nav keeps for it and its restart token, the ids each slot shows, and
the sidebar branches it has open with their page sizes. The browser turns clicks into these ops; nav
runs what the slots show. The ops over Web are :mod:`.web`.

Every op is a bare term the caller brackets, as the core ops are:
``nuspace.atomic(...)`` in code without flows. Each writes Conn and may read
Space to check a plane. One wrapper brackets itself: :func:`restart_cell`,
which writes Space or Conn as the slot's run says. Writes raise when they
cannot do what they say (:mod:`nuspace.errors`); reads that may find nothing
give NULL or a default. What a cell in a slot reads, and the links it
draws, are :mod:`.links`.

Safe for a worker to import: it pulls in no server.
"""

from __future__ import annotations

import nu
from nu.lang import UNSET, Unset
from nuspace.errors import Exists, Missing, Refused
from nuspace.ops import execs
from nuspace.ops.brackets import atomic
from nuspace.shapes.node import ROOT
from nuspace.shapes.space import Space
from nuspace.utils import MintId, keys_of
from nuspace.utils.checks import node_live
from nuspace.utils.tree import parent_of

from ..shapes import PAGE, VIEWERS, Conn


__all__ = [
    "close_tab",
    "collapse",
    "expand",
    "open_tab",
    "page_branch",
    "page_explorer",
    "restart_cell",
    "restart_slot",
    "reveal",
    "set_slot_params",
    "set_slots",
    "show",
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


def _slot_known(sid: nu.StrArg, slot: nu.StrArg) -> nu.Nu:
    """The tab has the slot.

    Raises:
        Missing: No such tab, or no slot by that id in it.
    """
    slots = _tabs[sid].slots
    return _tab_known(sid) >> nu.Ensure(
        slots.contains(slot), "tab ", sid, " has no slot ", slot, exc_cls=Missing
    )


# --- Tabs and slots -------------------------------------------------------------------------


def open_tab(sid: nu.StrArg) -> nu.Nu:
    """A browser tab connected: its ``Conn.connections[sid]`` row, no slots. Cost: O(1), 6 keys.

    Raises:
        Exists: A tab with that id is open.
    """
    row = _tabs[sid]
    return (
        nu.Reject(_tabs.contains(sid), "tab ", sid, " is open already", exc_cls=Exists)
        >> row.order.set(nu.List.create())
        >> row.slots.set(nu.Dict.create())
        >> row.shown.set(nu.Dict.create())
        >> row.expanded.set(nu.Dict.create())
        >> row.tray.set(nu.Dict.create())
    )


def close_tab(sid: nu.StrArg) -> nu.Nu:
    """The tab went away: its row and slots deleted, a real delete. nav stops their runs.

    Cost: O(its slots).

    Raises:
        Missing: No tab with that id.
    """
    return _tab_known(sid) >> _tabs.del_item(sid)


def _slot(sid: nu.StrArg, slot: nu.StrArg, plane: nu.StrArg, viewer: nu.StrArg) -> nu.Nu:
    """A new slot on ``plane``: no params, no run yet, no restart asked, a first page, a fresh ``opened`` token.

    The window goes back to one page, so a slot reused in place for another
    plane or viewer never keeps the old explorer's pages. What it shows is
    the tab's (:func:`show`), never written here: a show the browser sent
    before this open landed is kept.
    """
    row = _tabs[sid].slots[slot]
    return (
        row.plane.set(plane)
        >> row.params.set({})
        >> row.run.set("")
        >> row.restart.set("")
        >> row.viewer.set(viewer)
        >> row.window.set(PAGE)
        >> row.opened.set(MintId("so"))
    )


def set_slots(
    sid: nu.StrArg,
    order: nu.ListArg[str],
    planes: nu.DictArg[str, str],
    viewers: nu.DictArg[str, str] | Unset = UNSET,
) -> nu.Nu:
    """The tab's slots, left to right, rewritten whole as the browser sends them.

    ``order`` is the slot ids, ``planes`` the plane each one shows,
    ``viewers`` each one's viewer override (``""`` or left out: the rule,
    :func:`~nuspace.web.ops.viewer_of`). A slot new to the list gets its
    record (nav starts its run once its plane is there and its viewer is the
    plane's); one left out loses it (nav stops its run). A slot listed with
    another plane or another viewer than it had is a new slot. Reordering
    touches the order only. What a slot shows goes with it when it closes,
    and so does a show for a slot not listed that landed after its close
    (a late ``slot.shown``); a slot rewritten on another plane forgets what
    it showed of the old plane only, so a show for the new plane that
    landed first is kept. One plane may show in several slots. A plane not
    in the space or removed gets its slot all the same: the slot tells why
    there is nothing to draw, and a tab never gets stuck on a plane another
    tab removed. Cost: O(its slots and the slots it holds shows for).

    Raises:
        Missing: No tab with that id, or the space's root listed new.
        Refused: A slot listed twice, an empty slot or plane id, a slot with
            no plane, or a viewer none of :data:`~nuspace.web.shapes.VIEWERS`.
    """
    row = _tabs[sid]
    wanted = nu.List(order)
    shown = nu.Dict(planes)
    picked = nu.Dict(nu.Dict.create() if viewers is UNSET else viewers)

    def rewrite(held: nu.ObjectRef) -> nu.Nu:
        before = nu.List(held)

        def opened(at: nu.Nu) -> nu.Nu:
            slot = nu.Str(at)
            plane = nu.Str(shown.get_item(slot, ""))
            viewer = nu.Str(picked.get_item(slot, ""))
            was = row.slots[slot]
            same = (was.plane.fallback("") == plane).and_(was.viewer.fallback("") == viewer)
            had = before.contains(slot).and_(same)
            known = nu.List.of("", *VIEWERS).contains(viewer)
            old = nu.Str(was.plane.fallback(""))
            moved = before.contains(slot).and_(old != plane)
            forgot = nu.IfDo(
                moved.and_(row.shown.contains(slot)),
                row.shown[slot].planes.del_item(old, missing_ok=True),
            )
            fresh = (
                nu.Reject(slot == "", "an empty slot id", exc_cls=Refused)
                >> nu.Reject(plane == "", "slot ", slot, " shows no plane", exc_cls=Refused)
                >> nu.Reject(plane == ROOT, "no plane ", plane, exc_cls=Missing)
                >> nu.Ensure(known, "no viewer ", viewer, exc_cls=Refused)
                >> forgot
                >> _slot(sid, slot, plane, viewer)
            )
            return nu.IfDo(had.not_(), fresh)

        def closed(at: nu.Nu) -> nu.Nu:
            slot = nu.Str(at)
            gone = row.slots.del_item(slot, missing_ok=True) >> row.shown.del_item(
                slot, missing_ok=True
            )
            return nu.IfDo(wanted.contains(slot).not_(), gone)

        def stray(at: nu.Nu) -> nu.Nu:
            # A show for a slot no longer listed, written after its close.
            slot = nu.Str(at)
            return nu.IfDo(wanted.contains(slot).not_(), row.shown.del_item(slot, missing_ok=True))

        twice = nu.Int(nu.Count(nu.Unique(nu.Iter(wanted)))) != wanted.len()
        return (
            nu.Reject(twice, "a slot listed twice in tab ", sid, exc_cls=Refused)
            >> nu.ForEachDo(before, closed)
            >> nu.ForEachDo(keys_of(row.shown), stray)
            >> nu.ForEachDo(wanted, opened)
            >> row.order.set(wanted)
        )

    return _tab_known(sid) >> nu.let(rewrite, held=nu.list(row.order))


def set_slot_params(sid: nu.StrArg, slot: nu.StrArg, params: nu.DictArg[str, str]) -> nu.Nu:
    """Set the params a slot's cells read, eg a selected row. Its run keeps going. Cost: O(1), 1 key.

    Writes that one slot, never the order. Values are str.

    Raises:
        Missing: No such tab, or no slot by that id in it.
    """
    return _slot_known(sid, slot) >> _tabs[sid].slots[slot].params.set(params)


def show(
    sid: nu.StrArg,
    slot: nu.StrArg,
    plane: nu.StrArg,
    shown: nu.ListArg[str],
    hidden: nu.ListArg[str],
) -> nu.Nu:
    """What slot ``slot`` shows of ``plane`` moved: ``hidden`` let go, then ``shown`` held, one id each.

    What the CellFrame driver follows, one frame per id held. An id
    shown already, or hidden and not held, moves nothing, so a resend is
    harmless. Kept whether or not the slot's open has landed yet; it goes
    when the slot closes or the tab does, and a show that lands after its
    slot closed goes at the tab's next :func:`set_slots`. Cost: O(ids in
    the change), one key each.

    Raises:
        Missing: No tab with that id.
    """
    ids = _tabs[sid].shown[slot].planes[plane].ids

    def holds(at: nu.Nu) -> nu.Bool:
        return nu.Bool(nu.If(ids.exists(), ids.contains(at), False))

    def held(at: nu.Nu) -> nu.Nu:
        return nu.IfDo(holds(at).not_(), ids.set_item(at, True))

    let_go = nu.ForEachDo(hidden, lambda at: nu.IfDo(holds(at), ids.del_item(at)))
    return _tab_known(sid) >> let_go >> nu.ForEachDo(shown, held)


def page_explorer(sid: nu.StrArg, slot: nu.StrArg) -> nu.Nu:
    """The explorer in slot ``slot`` shows a page more cards (:data:`~nuspace.web.shapes.PAGE`). O(1), 1 key.

    Raises:
        Missing: No such tab, or no slot by that id in it.
    """
    window = _tabs[sid].slots[slot].window
    return _slot_known(sid, slot) >> window.set(window.fallback(PAGE) + PAGE)


def restart_slot(sid: nu.StrArg, slot: nu.StrArg) -> nu.Nu:
    """Ask nav to restart a slot's run: a new restart token. Cost: O(1), 1 key.

    nav stops the slot's run, if it is live, and adds a fresh one.

    Raises:
        Missing: No such tab, or no slot by that id in it.
    """
    token = _tabs[sid].slots[slot].restart
    return _slot_known(sid, slot) >> token.set(MintId("rs"))


def restart_cell(sid: nu.StrArg, slot: nu.StrArg, cell: nu.StrArg) -> nu.Nu:
    """Run one cell again in a tab's slot: its exec restarted in the slot's live run.

    The slot's run (the one nav keeps for it), when it is live: the cell's
    restart token is bumped (``nuspace.execs.restart``), so the plane's
    prog cancels the cell's current attempt and starts a new one, ``by``
    nobody but the prog; the other cells run on, the run stays. A run not
    started yet starts every cell anyway. Another slot on the same plane
    has its own run, untouched.

    When the slot has no live run (none recorded yet, or it ended), it falls
    back to :func:`restart_slot`: nav runs the whole plane again. With none
    recorded yet that means nav stops the run it is starting and adds a
    fresh one: one extra start, harmless. The user asked for a run here,
    so a run is asked for whatever nav is doing.

    A wrapper, not a bare op: it brackets itself, run it on its own. The
    restart is a Space commit, the fallback a Conn one, so the check and
    the restart land in one Space commit, and only when that one finds no
    live run does the Conn commit follow. Cost: O(1), a few reads and 3
    keys in one commit.

    Raises:
        Missing: No cell with that id, no slot by that id in the tab, or
            the cell is not on the slot's plane.
        Removed: The cell is removed.
    """
    run = nu.Str(_tabs[sid].slots[slot].run.fallback(""))
    row = Space.runs[run]
    going = nu.Bool(nu.If(run == "", False, row.ended_at.exists().not_()))
    again = execs.restart(run, cell)
    plane = nu.Str(_tabs[sid].slots[slot].plane.fallback(""))
    kids = Space.entries[plane].children
    on_plane = nu.Bool(nu.If(Space.entries.contains(plane), kids.contains(cell), False))
    mine = nu.Ensure(
        on_plane, "cell ", cell, " is not on the slot's plane ", plane, exc_cls=Missing
    )

    def decided(done: nu.ObjectRef) -> nu.Nu:
        in_run = (
            node_live(cell)
            >> _slot_known(sid, slot)
            >> mine
            >> nu.IfDo(going, again >> done.set(True))
        )
        fallback = nu.IfDo(nu.Bool(done).not_(), atomic(restart_slot(sid, slot)))
        return atomic(in_run) >> fallback

    return nu.let(decided, done=False)


def _opened(sid: nu.StrArg, plane: nu.StrArg) -> nu.Nu:
    """``plane``'s branch open in the tab, a page of it: already open, kept as it is."""
    expanded = _tabs[sid].expanded
    return nu.IfDo(expanded.contains(plane).not_(), expanded.set_item(plane, PAGE))


def expand(sid: nu.StrArg, plane: nu.StrArg) -> nu.Nu:
    """Open a branch in the tab's sidebar, a page of its child planes. Already open, a no-op.

    Cost: O(1), 1 key.

    Raises:
        Missing: No tab with that id.
    """
    return _tab_known(sid) >> _opened(sid, plane)


def page_branch(sid: nu.StrArg, plane: nu.StrArg) -> nu.Nu:
    """A branch in the tab's sidebar shows a page more child planes (:data:`~nuspace.web.shapes.PAGE`).

    A closed branch opens with one page, like :func:`expand`; root's is
    always open, a page to start. Cost: O(1), 1 key.

    Raises:
        Missing: No tab with that id.
    """
    size = _tabs[sid].expanded[plane]
    first = nu.Int(nu.If(nu.Str(plane) == ROOT, PAGE, 0))
    return _tab_known(sid) >> _tabs[sid].expanded.set_item(plane, size.fallback(first) + PAGE)


class _Up(nu.Shape):
    """A climb up the tree: the plane it stands on."""

    at = nu.StrRef.slot()


def reveal(sid: nu.StrArg, plane: nu.StrArg) -> nu.Nu:
    """Open every branch above ``plane`` in the tab's sidebar, so its row ships in the tree when it is in its branch's window.

    A plane past its branch's window (the first :data:`~nuspace.web.shapes.PAGE`
    child planes, more as the tab pages) does not ship: its branch opens, its
    row waits for the pages before it. A known gap.

    Climbs each plane's one parent up to root, root left out, and opens
    each one like :func:`expand`, a branch open already keeping its size.
    The plane's own branch stays as it is. A top level plane, or no plane,
    opens nothing. Cost: O(depth), one read and one key
    a level.

    Raises:
        Missing: No tab with that id.
    """
    at = _Up.at
    step = _opened(sid, at) >> at.set(parent_of(at))
    climb = nu.WhileDo((at != "").and_(at != ROOT), step)
    return _tab_known(sid) >> nu.let(_Up, climb, at=parent_of(plane))


def collapse(sid: nu.StrArg, plane: nu.StrArg) -> nu.Nu:
    """Close a branch in the tab's sidebar. Already closed, a no-op. Cost: O(1), 1 key.

    Raises:
        Missing: No tab with that id.
    """
    return _tab_known(sid) >> _tabs[sid].expanded.del_item(plane, missing_ok=True)
