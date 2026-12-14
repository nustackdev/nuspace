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
- **looks.** Every plane a desk links to, original or recent, goes into
  the tab's space store (:mod:`nuspace.web.refs.space`) as its node row,
  so a tab names an item it neither has open nor sees in its lazy tree,
  from the one store every surface reads titles and icons from. One arm
  per plane a desk links, under that desk's arm: it ships that plane's
  row again when its chain to root (a rename, a removal, a restore or a
  move along it) or icon moves, only when the row differs; with no node,
  or removed, ``drop_nodes``. Never a read of the other desks' planes.

Each follower re-reads a few times in its first second
(``nu.RECHECK_AFTER``); a later missed notification leaves the tab stale
until the next change.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nuspace
from nuspace.ops.brackets import atomic
from nuspace.shapes.space import Space
from nuspace.utils.tree import parent_of
from nuspace.utils.watch import follow_chain
from nuspace.web import ops as web
from nuspace.web.drivers._arms import Arms, field_dict, field_dicts, field_str
from nuspace.web.ops.desks import ops as desk_ops
from nuspace.web.ops.desks.model import DeskView, Items, PlanesOf
from nuspace.web.ops.info import chain_or_none, node_row
from nuspace.web.refs import desks as interactions
from nuspace.web.refs.lists import ListOps, ship_ops
from nuspace.web.shapes import Web


if TYPE_CHECKING:
    from collections.abc import Callable

    from nustd.ui.core import Ref

    from ..refs.space import SpaceRef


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


def _look(arms: Arms, space: SpaceRef, plane: nu.Str) -> nu.Nu:
    """One desk plane's row in the space store, shipped when it differs; with no node, or removed, dropped.

    Followed along its chain to root (:func:`~nuspace.utils.watch.follow_chain`)
    and its own ``icon``. A plane a desk lets go of stays in the store,
    which other surfaces may show it from.
    """

    def keep(last: nu.ObjectRef) -> nu.Nu:
        def got(held: nu.ObjectRef) -> nu.Nu:
            now = nu.Dict(held)
            row = nu.List.of(now["row"])
            sent = nu.IfDo(
                nu.Bool(now["there"]), space.set_nodes(row), space.drop_nodes(nu.List.of(plane))
            )
            return nu.IfDo(nu.Object(now) != nu.Object(last), sent >> last.set(now))

        there = nuspace.cell.exists(nuspace.Cell.from_id(plane))
        read = nu.Dict.of(there=there, row=nu.If(there, node_row(plane, parent_of(plane)), None))
        ship = arms.guard(nu.let(got, held=atomic(read)), "looks")
        icon = Space.nodes[plane].icon.on_change()
        return follow_chain(chain_or_none(plane), ship, also=icon)

    return arms.kept(nu.let(keep, last=None), "looks")


def _desk(arms: Arms, desks: Ref, space: SpaceRef, desk_id: nu.Str) -> nu.Nu:
    """One desk, live: shipped whole on any write under it, and its planes' rows; gone, dropped."""
    desk = Web.desks[desk_id]
    written = atomic(Web.desks.on_child_change(desk_id))

    def read(into: nu.ObjectRef) -> nu.Nu:
        return atomic(into.set(DeskView(desk.extract())))

    def send(held: nu.Object) -> nu.Nu:
        return interactions.set_desk(desks, desk_id, nu.Dict(held))

    planes = nu.List(PlanesOf(desk.extract()))
    looks = nu.ReconcileLatestEach(
        atomic(planes),
        written,
        lambda p: _look(arms, space, nu.Str(p)),
        after=nu.RECHECK_AFTER,
    )
    shipped = arms.distinct("desk", [written], read, send)
    live = nu.ParallelAsync(shipped, arms.kept(looks, "looks"))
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


def desks_feed(desks: Ref, space: SpaceRef, toasts: Ref) -> nu.Nu:
    """The desks, the roles and the desk planes' rows of one tab, live, as one term. Built per tab, never ends.

    Args:
        desks: The shell's desks ref.
        space: The tab's SpaceRef, where the desk planes' rows ship.
        toasts: The tab's toast ref, where a failed event shows.
    """
    arms = Arms("desks", toasts)

    def op(name: str, change: nu.Nu, run: Callable[[nu.Nu], nu.Nu]) -> nu.Nu:
        return arms.event(name, change, lambda ev: atomic(run(ev)))

    each = nu.ReactLatestEach(
        atomic(Web.desks.on_children_change(emit=lambda k: k[-1])),
        lambda d: arms.kept(_desk(arms, desks, space, nu.Str(d)), "desk"),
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
