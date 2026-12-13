"""One arm per browser tab: the tab's row, its slot arm and its drivers.

A device is a way into the space with its own store: it calls ops like
anyone. Per tab, one arm:

1. ``web.open_tab(sid)``: the tab's ``Conn.connections[sid]`` row;
2. in parallel: the pane arm, and the shell boot followed by the sidebar,
   viewer and desks feeds. The pane arm subscribes beside the boot rather than
   after it, so the browser's first ``planes.open`` cannot land before
   anybody listens;
3. on every way out, ``web.close_tab(sid)``: nav stops its panes' runs.

**The pane arm.** The viewer's ``planes.open`` carries the full ordered
list of open panes by their own ids, left to right, the plane each shows
and each pane's params. It becomes ``web.set_panes`` (the order whole: a
new pane gets its row, nav runs it when the web viewer draws it), then
``web.set_pane_params`` for each pane whose params moved, and
``web.reveal`` for each plane newly open, all in one Conn commit, then
``web.visit`` for each plane newly open (not a plane a role names, nor one
missing). The reveal opens the sidebar branches above a new
pane's plane for this tab, so the tree reships with its row in reach: the
browser never climbs a tree that holds only open branches.
The cells of every pane leaving the list are erased as drawn first, one
frame per pane, so nothing of a closed pane stays on screen. The browser opens a new plane
as soon as its create comes back, so the arm waits a moment for a plane
new to the list before it asks.

**A failed interaction toasts.** Every browser event, ``planes.open``
included, runs under one guard: its error's type and message show on the
tab (:meth:`~nuspace.web.drivers._arms.Arms.event`).

**Undo.** A delete toast's Undo comes back on the tab's toaster
(:func:`~nuspace.web.drivers.toast.undo_feed`): the plane or the cells
restored, in one commit, each back where it was.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nuspace
from nuspace.cell import Cell
from nuspace.ops.brackets import atomic

from .. import ops as web
from ..drivers._arms import Arms, field_dict, field_ids
from ..drivers.desks import desks_feed
from ..drivers.shell import listing_feed
from ..drivers.sidebar import sidebar_feed
from ..drivers.toast import undo_feed
from ..drivers.viewer import viewer_feed
from ..refs.shell import Shell
from ..refs.viewer import on_open
from ..shapes import Conn, Web
from ..tab.rooting import cells_ui


if TYPE_CHECKING:
    from nustd.ui.core import Ref


__all__ = ["OPEN_WAIT", "connection", "pane_arm"]


#: How long the pane arm waits for a plane new to the list to land, in seconds:
#: the browser opens a plane it creates while the create is in flight.
OPEN_WAIT = 2.0


def _landed(planes: nu.List) -> nu.Nu:
    """Wait for every plane to be in the space, capped at :data:`OPEN_WAIT`.

    A create may still be in flight. What never lands opens anyway: the
    viewer says it is missing. No second wait for a web row: every plane
    shows on the web, its view is optional.
    """
    # Each plane's ``kind``: written once, by its add, in the commit that places it.
    landing = nu.OnAnyEach(planes, lambda p: nuspace.Space.nodes[nu.Str(p)].kind.on_change())
    absent = planes.iter().filter(lambda p: nuspace.cell.exists(Cell.from_id(p)).not_())
    ready = nu.Int(nu.Count(absent)) == 0
    waited = nu.WaitUntil(atomic(landing), atomic(ready), after=(0.05, 0.2, 0.5))
    return nu.Timeout(OPEN_WAIT, waited, on_timeout=nu.Noop())


def pane_arm(viewer: Ref, sid: nu.StrArg, arms: Arms) -> nu.Nu:
    """The tab's panes, as the viewer has them open. Never ends.

    Per ``planes.open``: erase what closed, wait for planes new to the
    list, then ``set_panes``, the params that moved and the sidebar path
    to each plane newly open, then a visit for each plane newly open. Each
    step is its own commit, Conn then Web.
    """
    tab = Conn.connections[sid]

    def route(event: nu.Nu) -> nu.Nu:
        wanted = field_ids(event, "pane_ids")
        planes = field_dict(event, "planes")
        given = field_dict(event, "params")

        def opened(held: nu.ObjectRef) -> nu.Nu:
            before = nu.Dict(held)

            def shows(at: nu.Nu) -> nu.Str:
                return nu.Str(planes.get_item(nu.Str(at), ""))

            def kept(at: nu.Nu) -> nu.Bool:
                pane = nu.Str(at)
                return before.contains(pane).and_(nu.Str(before.get_item(pane, "")) == shows(pane))

            new = wanted.iter().filter(lambda p: kept(p).not_()).to_list()
            shown_new = nu.List(new).iter().map(shows).filter(lambda p: nu.Str(p) != "")
            fresh = nu.List(nu.Collect(nu.Unique(nu.Iter(shown_new.to_list()))))
            gone = nu.list(before.keys()).iter().filter(lambda p: kept(p).not_()).to_list()

            def params(at: nu.Nu) -> nu.Nu:
                pane = nu.Str(at)
                pairs = nu.Dict(given.get_item(pane, nu.Dict.create()))
                moved = tab.panes[pane].params.fallback({}) != pairs
                return nu.IfDo(moved, web.set_pane_params(sid, pane, pairs))

            def visited(at: nu.Nu) -> nu.Nu:
                # A plane a role names lives in the sidebar's nav section: no visit.
                plane = nu.Str(at)
                skip = nu.list(Web.roles.values()).contains(plane)
                # A pane told it is missing is no visit; nor is a cell (``visit`` refuses it).
                row = nuspace.Space.nodes[plane]
                shown = nuspace.cell.exists(Cell.from_id(plane)).and_(
                    row.kind.fallback("") == "plane"
                )
                return atomic(nu.IfDo(skip.not_().and_(shown), web.visit(Cell.from_id(plane))))

            return (
                nu.ForEachDo(gone, lambda p: cells_ui(viewer, nu.Str(p)).erase())
                >> _landed(fresh)
                >> atomic(
                    web.set_panes(sid, wanted, planes)
                    >> nu.ForEachDo(wanted, params)
                    >> nu.ForEachDo(fresh, lambda p: web.reveal(sid, nu.Str(p)))
                )
                >> nu.ForEachDo(fresh, visited)
            )

        def shown(at: nu.Nu) -> nu.Nu:
            pane = nu.Str(at)
            return nu.List.of(pane, tab.panes[pane].plane.fallback(""))

        listed = nu.If(
            tab.order.exists(), nu.list(tab.order).iter().map(shown).to_list(), nu.Literal([])
        )
        return nu.let(opened, held=nu.dict(atomic(listed)))

    return arms.event("open", on_open(viewer), route)


def connection(sid: nu.StrArg) -> nu.Nu:
    """What one browser tab runs, with its session bound. Never ends.

    Its menus and the specs a cell's or plane's info names come from the
    listing the store holds (:mod:`.specs`), read as it runs: the same
    term serves every tab, and a rescan reaches the tabs already open.

    Args:
        sid: The tab id.
    """
    arms = Arms("device", Shell.toast)
    feeds = Shell.boot() >> nu.ParallelAsync(
        listing_feed(Shell.viewer, Shell.sidebar),
        sidebar_feed(Shell.sidebar, sid, Shell.toast),
        viewer_feed(Shell.viewer, sid, Shell.toast),
        desks_feed(Shell.desks, Shell.toast),
        undo_feed(Shell.toast),
    )
    gone = atomic(nu.IfDo(Conn.connections.contains(sid), web.close_tab(sid)))
    return nu.TryCatch(
        atomic(web.open_tab(sid)) >> nu.ParallelAsync(pane_arm(Shell.viewer, sid, arms), feeds),
        finally_=gone,
    )
