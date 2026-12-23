"""One arm per browser tab: the tab's row, its slot arm and its drivers.

A device is a way into the space with its own store: it calls ops like
anyone. Per tab, one arm:

1. ``web.open_tab(sid)``: the tab's ``Conn.connections[sid]`` row;
2. in parallel: the slot arm, and the shell boot followed by the listing,
   sidebar, shell, space, rows, desks and tray drivers. The slot arm subscribes
   beside the boot rather than after it, so the browser's first
   ``slots.open`` cannot land before anybody listens;
3. on every way out, ``web.close_tab(sid)``: nav stops its slots' runs,
   and the store rows the tab watched go with its row.

**The slot arm.** ShellRef's ``slots.open`` carries the full ordered list
of open slots, ``{slot, plane, params, viewer}`` each, left to right. It
becomes ``web.set_slots`` (the order whole: a new slot gets its record, nav
runs it when the plane draws itself), then ``web.set_slot_params`` for each
slot whose params moved, and ``web.reveal`` for each plane newly open, all
in one Conn commit, then ``web.visit`` for each plane newly open (not a
plane a role names, nor one missing). The reveal opens the sidebar branches
above a new slot's plane for this tab, so the tree reships with its row in
reach when it sits in its branch's first page: the browser never climbs a
tree that holds only open branches. What
every slot leaving the list drew is erased first, one frame per slot, so
nothing of a closed slot stays on screen. The browser opens a new plane as
soon as its create comes back, so the arm waits a moment for a plane new to
the list before it asks.

**A failed interaction toasts.** Every browser event, ``slots.open``
included, runs under one guard: its error's type and message show on the
tab (:meth:`~nuspace.web.drivers._arms.Arms.event`).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nuspace
from nuspace.cell import Cell
from nuspace.ops.brackets import atomic

from .. import ops as web
from ..drivers._arms import Arms, field_dicts
from ..drivers.desks import desks_feed
from ..drivers.rows import rows_feed
from ..drivers.shell import listing_feed, shell_feed
from ..drivers.sidebar import sidebar_feed
from ..drivers.space import space_feed
from ..drivers.tray import tray_feed
from ..refs.shell import Shell
from ..refs.slot import slot_ui
from ..shapes import Conn, Web


if TYPE_CHECKING:
    from ..refs.shell import ShellRef


__all__ = ["OPEN_WAIT", "connection", "slot_arm"]


#: How long the slot arm waits for a plane new to the list to land, in seconds:
#: the browser opens a plane it creates while the create is in flight.
OPEN_WAIT = 2.0


def _landed(planes: nu.List) -> nu.Nu:
    """Wait for every plane to be in the space, capped at :data:`OPEN_WAIT`.

    A create may still be in flight. What never lands opens anyway: the
    slot says it is absent. No second wait for a web row: every plane
    shows on the web, its view is optional.
    """
    # Each plane's ``kind``: written once, by its add, in the commit that places it.
    landing = nu.OnAnyEach(planes, lambda p: nuspace.Space.nodes[nu.Str(p)].kind.on_change())
    absent = planes.iter().filter(lambda p: nuspace.cell.exists(Cell.from_id(p)).not_())
    ready = nu.Int(nu.Count(absent)) == 0
    waited = nu.WaitUntil(atomic(landing), atomic(ready), after=(0.05, 0.2, 0.5))
    return nu.Timeout(OPEN_WAIT, waited, on_timeout=nu.Noop())


def slot_arm(shell: ShellRef, sid: nu.StrArg, arms: Arms) -> nu.Nu:
    """The tab's slots, as the shell has them open. Never ends.

    Per ``slots.open``: erase what closed, wait for planes new to the
    list, then ``set_slots``, the params that moved and the sidebar path
    to each plane newly open, then a visit for each plane newly open. Each
    step is its own commit, Conn then Web.
    """
    tab = Conn.connections[sid]

    def route(event: nu.Nu) -> nu.Nu:
        listed = field_dicts(event, "slots")

        def field(name: str, default: object) -> nu.Dict:
            pairs = listed.iter().map(
                lambda r: nu.List.of(nu.Dict(r)["slot"], nu.Dict(r).get_item(name, default))
            )
            return nu.Dict(nu.dict(pairs.to_list()))

        wanted = nu.List(listed.iter().map(lambda r: nu.Str(nu.Dict(r)["slot"])).to_list())
        planes, viewers, given = field("plane", ""), field("viewer", ""), field("params", {})

        def opened(held: nu.ObjectRef) -> nu.Nu:
            before = nu.Dict(held)

            def shows(at: nu.Nu) -> nu.Str:
                return nu.Str(planes.get_item(nu.Str(at), ""))

            def kept(at: nu.Nu) -> nu.Bool:
                slot = nu.Str(at)
                now = nu.List.of(shows(slot), viewers.get_item(slot, ""))
                return before.contains(slot).and_(nu.List(before.get_item(slot, [])) == now)

            new = wanted.iter().filter(lambda p: kept(p).not_()).to_list()
            shown_new = nu.List(new).iter().map(shows).filter(lambda p: nu.Str(p) != "")
            fresh = nu.List(nu.Collect(nu.Unique(nu.Iter(shown_new.to_list()))))
            gone = nu.list(before.keys()).iter().filter(lambda p: kept(p).not_()).to_list()

            def params(at: nu.Nu) -> nu.Nu:
                slot = nu.Str(at)
                pairs = nu.Dict(given.get_item(slot, nu.Dict.create()))
                moved = tab.slots[slot].params.fallback({}) != pairs
                return nu.IfDo(moved, web.set_slot_params(sid, slot, pairs))

            def visited(at: nu.Nu) -> nu.Nu:
                # A plane a role names lives in the sidebar's nav section: no visit.
                plane = nu.Str(at)
                skip = nu.list(Web.roles.values()).contains(plane)
                # A slot told it is absent is no visit; nor is a cell (``visit`` refuses it).
                row = nuspace.Space.nodes[plane]
                shown = nuspace.cell.exists(Cell.from_id(plane)).and_(
                    row.kind.fallback("") == "plane"
                )
                return atomic(nu.IfDo(skip.not_().and_(shown), web.visit(Cell.from_id(plane))))

            return (
                nu.ForEachDo(gone, lambda p: slot_ui(shell, nu.Str(p)).erase())
                >> _landed(fresh)
                >> atomic(
                    web.set_slots(sid, wanted, planes, viewers)
                    >> nu.ForEachDo(wanted, params)
                    >> nu.ForEachDo(fresh, lambda p: web.reveal(sid, nu.Str(p)))
                )
                >> nu.ForEachDo(fresh, visited)
            )

        def shown(at: nu.Nu) -> nu.Nu:
            slot = nu.Str(at)
            row = tab.slots[slot]
            return nu.List.of(slot, nu.List.of(row.plane.fallback(""), row.viewer.fallback("")))

        held = nu.If(
            tab.order.exists(), nu.list(tab.order).iter().map(shown).to_list(), nu.Literal([])
        )
        return nu.let(opened, held=nu.dict(atomic(held)))

    return arms.event("open", shell.on("slots.open"), route)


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
        listing_feed(Shell.shell, Shell.sidebar),
        sidebar_feed(Shell.sidebar, Shell.space, sid, Shell.toast),
        shell_feed(Shell.shell, sid, Shell.toast),
        space_feed(Shell.space, sid, Shell.toast),
        rows_feed(Shell.space, sid, Shell.toast),
        desks_feed(Shell.desks, Shell.toast),
        tray_feed(Shell.tray, sid),
    )
    gone = atomic(nu.IfDo(Conn.connections.contains(sid), web.close_tab(sid)))
    return nu.TryCatch(
        atomic(web.open_tab(sid)) >> nu.ParallelAsync(slot_arm(Shell.shell, sid, arms), feeds),
        finally_=gone,
    )
