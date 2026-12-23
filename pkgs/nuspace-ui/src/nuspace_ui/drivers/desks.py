"""The desks feed: one arm per interaction, all in parallel, for one tab. Host only.

- **browser to store.** A desk event runs its ops in one Web commit: a
  create, a rename, a delete, a move, or ``items.write``, item writes on
  one desk or more (a move across desks is one of these). A failure toasts
  on the tab (:meth:`~nuspace.web.drivers._arms.Arms.event`) and writes nothing.
- **store to browser, per desk.** One arm per desk, followed by its id
  (``ReactLatestEach``): a desk created or deleted wakes its own arm, which
  re-reads it. Live, the arm ships it whole as ``set_desk`` (read back as
  ``{name, items}``) again whenever anything under it is written; gone,
  ``drop_desk``. A write to one desk ships that desk only.
- **order.** The desks' sidebar order, by change: ``desks.insert`` and
  ``desks.remove`` of ids against what was sent, from ``desks.clear``.
  Woken by a desk added or deleted and by a move, never by a desk's own
  writes. The desks are a handful the user made, read whole per wake.
- **roles.** The roles changed: the roles ship again.

A desk item names a plane by id only: the browser watches that plane's
entry and node rows in its space store (:mod:`.rows`), the one store
every surface reads titles and icons from.

Each follower re-reads a few times in its first second
(``nu.RECHECK_AFTER``); a later missed notification leaves the tab stale
until the next change.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
from nuspace.ops.brackets import atomic
from nuspace.web import ops as web
from nuspace.web.drivers._arms import Arms, field_dict, field_dicts, field_str
from nuspace.web.ops.desks import ops as desk_ops
from nuspace.web.ops.desks.model import DeskView, Items
from nuspace.web.refs import desks as interactions
from nuspace.web.refs.lists import ListOps, ship_ops
from nuspace.web.shapes import Web


if TYPE_CHECKING:
    from collections.abc import Callable

    from nustd.ui.core import Ref


__all__ = ["desks_feed"]


def _ship(read: nu.Nu, send: Callable[[nu.Dict], nu.Nu]) -> nu.Nu:
    """``read`` in one snapshot, then ``send(value)`` to the browser."""
    return nu.let(lambda held: send(nu.Dict(held)), held=atomic(read))


def _create(ev: nu.Nu) -> nu.Nu:
    """``desk.create``: the desk, last, then its items in their order."""
    desk_id = field_str(ev, "desk_id")
    desk = field_dict(ev, "desk")
    made = desk_ops.create_desk(nu.Str(desk["name"]), id=desk_id)
    return made >> desk_ops.write_items(desk_id, Items(desk["items"]))


def _move(ev: nu.Nu) -> nu.Nu:
    """``desk.move``: in front of ``before``, last for ``""``."""
    desk_id, before = field_str(ev, "desk_id"), field_str(ev, "before")
    return nu.IfDo(
        before == "", desk_ops.move_desk(desk_id), desk_ops.move_desk(desk_id, before=before)
    )


def _write(ev: nu.Nu) -> nu.Nu:
    """``items.write``: each desk's writes in turn, the caller's one commit around them all."""

    def one(held: nu.Nu) -> nu.Nu:
        w = nu.Dict(held)
        return desk_ops.write_items(nu.Str(w["desk_id"]), w["sets"], w["deletes"], w["order"])

    return nu.ForEachDo(field_dicts(ev, "writes"), one)


def _desk(arms: Arms, desks: Ref, desk_id: nu.Str) -> nu.Nu:
    """One desk, live: shipped whole on any write under it; gone, dropped."""
    desk = Web.desks[desk_id]
    written = atomic(Web.desks.on_child_change(desk_id))

    def read(into: nu.ObjectRef) -> nu.Nu:
        return atomic(into.set(DeskView(desk.extract())))

    def send(held: nu.Object) -> nu.Nu:
        return interactions.set_desk(desks, desk_id, nu.Dict(held))

    live = arms.distinct("desk", [written], read, send)
    dropped = arms.guard(interactions.drop_desk(desks, desk_id), "desk")
    return nu.IfDo(atomic(Web.desks.contains(desk_id)), live, dropped)


def _order(arms: Arms, desks: Ref) -> nu.Nu:
    """The desks' sidebar order, by change against what was sent. Never ends."""
    wake = nu.OnAny(Web.desks.on_children_change(), Web.desks.on_order_change())

    def follow(sent: nu.ObjectRef) -> nu.Nu:
        def ship(held: nu.ObjectRef) -> nu.Nu:
            ids = nu.List(held)
            sends = ship_ops(
                ListOps(nu.List(sent), ids),
                lambda i, a: interactions.desks_insert(desks, i, a),
                lambda i: interactions.desks_remove(desks, i),
            )
            return sends >> sent.set(ids)

        passed = arms.guard(nu.let(ship, held=atomic(nu.list(Web.desks.keys()))), "order")
        cleared = interactions.desks_clear(desks)
        return cleared >> nu.Reconcile(atomic(wake), passed, after=nu.RECHECK_AFTER)

    return arms.kept(nu.let(follow, sent=nu.List.create()), "order")


def desks_feed(desks: Ref, toasts: Ref) -> nu.Nu:
    """The desks and the roles of one tab, live, as one term. Built per tab, never ends.

    Args:
        desks: The shell's desks ref.
        toasts: The tab's toast ref, where a failed event shows.
    """
    arms = Arms("desks", toasts)

    def op(name: str, change: nu.Nu, run: Callable[[nu.Nu], nu.Nu]) -> nu.Nu:
        return arms.event(name, change, lambda ev: atomic(run(ev)))

    each = nu.ReactLatestEach(
        atomic(Web.desks.on_children_change(emit=lambda k: k[-1])),
        lambda d: arms.kept(_desk(arms, desks, nu.Str(d)), "desk"),
        initial=atomic(nu.list(Web.desks.keys())),
    )
    shipped_roles = _ship(Web.roles.extract(), lambda r: interactions.set_roles(desks, r))
    return nu.ParallelAsync(
        each,
        _order(arms, desks),
        arms.states(
            "roles",
            [atomic(Web.roles.on_children_change()), atomic(Web.roles.on_descendants_change("*"))],
            shipped_roles,
        ),
        op("create", interactions.on_create_desk(desks), _create),
        op(
            "rename",
            interactions.on_rename_desk(desks),
            lambda ev: desk_ops.rename_desk(field_str(ev, "desk_id"), field_str(ev, "name")),
        ),
        op(
            "delete",
            interactions.on_delete_desk(desks),
            lambda ev: desk_ops.delete_desk(field_str(ev, "desk_id")),
        ),
        op("move", interactions.on_move_desk(desks), _move),
        op("write", interactions.on_write_items(desks), _write),
        op(
            "role",
            interactions.on_set_role(desks),
            lambda ev: web.set_role(field_str(ev, "role"), field_str(ev, "plane_id")),
        ),
    )
