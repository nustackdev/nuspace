"""The ShellRef driver: the tab's slots, its menus and its two shell events. Host only.

**Which slots are open** is the tab's slot order,
``Conn.connections[sid].order``, written by the device from the browser's
``slots.open`` (:mod:`nuspace.web.device.connection`). One arm per open of a
slot (:func:`~nuspace.web.drivers.slot.slot_arm`), under
``ReconcileLatestEach``: a slot opened gets its arm, a slot closed has its
arm cancelled and drained, the other slots' arms are untouched.

**An arm is one open, not one slot id.** Each arm is keyed by the slot and
its ``opened`` token, minted every time the slot opens. The browser drops a
closed slot's node at once, and a close and reopen sent back to back can
leave the order reading the same by the time the reconcile reads it: keyed
on the id alone, the arm would live on and never ship the node again. Keyed
on the open, the reopen is a new element, so the old arm is cancelled and
drained (its erase goes first) and a new one ships the slot whole.

**Events.** ``url.resolve`` is answered once on the shell
(:func:`nuspace.web.resolve`); ``slot.restart`` asks nav for a new run of
that slot (:func:`nuspace.web.restart_slot`); ``slot.shown`` keeps what a
slot shows, per id (:func:`nuspace.web.show`), one event at a time in the
order sent, so a hide never overtakes its show; ``explorer.page`` grows an
explorer's window a page. ``slots.open`` is the device's own arm.

**Menus.** :func:`listing_feed` ships the ``/`` menu on the shell and the
``+`` popup on the sidebar, from the listing the store holds.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
from nuspace.ops.brackets import atomic

from .. import ops as web
from ..ops.specs import entries, held
from ..refs.sidebar import set_registered
from ..shapes import Conn
from ._arms import Arms, field_ids, field_str
from .slot import slot_arm


if TYPE_CHECKING:
    from collections.abc import Iterable

    from nuspace.specs import CellSpec
    from nustd.ui.core import Ref

    from ..refs.shell import ShellRef
    from ..refs.space import SpaceRef


__all__ = ["OPEN", "listing_feed", "shell_feed", "slash_entries"]


#: Between a slot id and its ``opened`` token in an arm's key. Never in an
#: id, which is key chars only.
OPEN = ":"


def slash_entries(cells: Iterable[CellSpec]) -> list[dict]:
    """The ``/`` menu's entries, ``{name, label, group, icon, description, tags}`` in registry order.

    Plain data, as the listing holds them (:func:`nuspace.web.ops.specs.entries`).
    """
    return entries(cells)


def listing_feed(shell: ShellRef, sidebar: Ref) -> nu.Nu:
    """The menus of one tab, from the listing held: shipped at once and again on every scan. Never ends.

    The shell gets the ``/`` menu's entries, the sidebar the ``+`` popup's
    (:mod:`nuspace.web.ops.specs`). A reload chip pressed in any tab
    rescans, and every tab ships its menus again.
    """

    def ship(got: nu.ObjectRef) -> nu.Nu:
        listed = nu.Dict(got)
        return shell.set_cell_specs(nu.List(listed["cells"])) >> set_registered(
            sidebar, nu.List(listed["planes"])
        )

    shipped = nu.let(ship, got=atomic(held()))
    return Arms("listing").state("listing", atomic(Conn.listing.on_change()), shipped)


def _slots(arms: Arms, shell: ShellRef, space: SpaceRef, sid: nu.StrArg) -> nu.Nu:
    """One :func:`~nuspace.web.drivers.slot.slot_arm` per open of a slot. Never ends."""
    tab = Conn.connections[sid]

    def opening(at: nu.Nu) -> nu.Str:
        slot = nu.Str(at)
        return slot + OPEN + nu.Str(tab.slots[slot].opened.fallback(""))

    def arm(at: nu.Nu) -> nu.Nu:
        slot = nu.Str(nu.Str(at).partition(OPEN)[0])
        # The slot's plane is fixed for its open: read once. None read: the slot
        # closed as its arm started (its tab went), and there is nothing to draw.
        return nu.let(
            lambda got: nu.IfDo(
                nu.Str(got) != "", slot_arm(arms, shell, space, sid, slot, nu.Str(got))
            ),
            got=atomic(tab.slots[slot].plane.fallback("")),
        )

    listed = nu.If(
        tab.order.exists(), nu.list(tab.order).iter().map(opening).to_list(), nu.Literal([])
    )
    changed = nu.OnAny(tab.order.on_change(), tab.slots.on_descendants_change("*", "opened"))
    return arms.kept(nu.ReconcileLatestEach(atomic(listed), atomic(changed), arm), "slots")


def shell_feed(shell: ShellRef, space: SpaceRef, sid: nu.StrArg, toasts: Ref) -> nu.Nu:
    """The shell of one tab, live: its slots, URL answers, slot restarts, shown ids and explorer pages. Never ends.

    Args:
        shell: The shell's ShellRef, the slots' parent.
        space: The tab's SpaceRef, the store every slot feeds.
        sid: The tab, whose row must exist before this runs.
        toasts: The tab's toast ref, where a failed event shows.
    """
    arms = Arms("shell", toasts)

    def answer(ev: nu.Nu) -> nu.Nu:
        url = field_str(ev, "url")
        return nu.let(
            lambda got: shell.set_resolved(url, nu.Str(got)), got=atomic(web.resolve(url))
        )

    return nu.ParallelAsync(
        _slots(Arms("slot", toasts), shell, space, sid),
        arms.event("resolve", shell.on("url.resolve"), answer),
        arms.event(
            "restart",
            shell.on("slot.restart"),
            lambda ev: atomic(web.restart_slot(sid, field_str(ev, "slot"))),
        ),
        arms.event("shown", shell.on("slot.shown"), lambda ev: atomic(_shown(sid, ev))),
        arms.event(
            "explorer.page",
            shell.on("explorer.page"),
            lambda ev: atomic(web.page_explorer(sid, field_str(ev, "slot"))),
        ),
    )


def _shown(sid: nu.StrArg, ev: nu.Nu) -> nu.Nu:
    """A ``slot.shown``: its hides, then its shows, kept on the tab. Bare."""
    slot, plane = field_str(ev, "slot"), field_str(ev, "plane")
    return web.show(sid, slot, plane, field_ids(ev, "show"), field_ids(ev, "hide"))
