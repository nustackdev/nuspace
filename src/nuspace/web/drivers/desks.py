"""The desks feed: one arm per interaction, all in parallel, for one tab. Host only.

- **browser to store.** A desk event runs its ops in one Web commit: a
  create, a rename, a delete, a move, or ``items.write``, item writes on
  one desk or more (a move across desks is one of these). A failure toasts
  on the tab (:meth:`~nuspace.web.drivers._arms.Arms.event`) and writes nothing.
- **store to browser.** Any desk write (a desk created, renamed, moved or
  deleted, an item set, moved or taken off, by any tab or program): every
  desk ships again, whole, read back as ``{name, items}``, in sidebar
  order, with that order as a list. A desk is a few hundred bytes, so
  shipping all of them is cheaper than tracking which one moved. The roles
  changed: the roles ship again.
- **looks.** Every plane a desk links to, original or recent, goes into
  the tab's space store (:mod:`nuspace.web.refs.space`) as its node row,
  so a tab names an item it neither has open nor sees in its lazy tree,
  from the one store every surface reads titles and icons from. Read
  again when the desks change, or a desk plane's chain to root (a rename,
  a removal, a restore or a move along it) or icon does, never on a write
  elsewhere. ``set_nodes`` carries only the rows that differ from the last
  shipped; a linked plane with no node, or removed, is ``drop_nodes``.

Level, with no re-checks, as the sidebar: a missed notification leaves
the tab stale until the next change.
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
from nuspace.web.ops.desks.model import DeskPlanes, DesksView, Items
from nuspace.web.ops.info import chain_or_none, node_row
from nuspace.web.refs import desks as interactions
from nuspace.web.shapes import Web


if TYPE_CHECKING:
    from collections.abc import Callable

    from nustd.ui.core import Ref

    from ..refs.space import SpaceRef


__all__ = ["desks_feed", "looks"]


def _ship(read: nu.Nu, send: Callable[[nu.Dict], nu.Nu]) -> nu.Nu:
    """``read`` in one snapshot, then ``send(value)`` to the browser."""
    return nu.let(lambda held: send(nu.Dict(held)), held=atomic(read))


def looks() -> nu.Dict:
    """``{rows, gone}`` for every plane a desk links to, original or recent. Bare read.

    ``rows`` is each live one's node row by id (:func:`~nuspace.web.ops.info.node_row`),
    ``gone`` the ids with no node or removed. Cost: one read of the desks,
    O(depth) reads a plane on them.
    """
    planes = nu.List(nu.Collect(nu.Unique(nu.Iter(nu.List(DeskPlanes(Web.desks.extract()))))))

    def there(p: nu.Nu) -> nu.Bool:
        return nuspace.cell.exists(nuspace.Cell.from_id(nu.Str(p)))

    def row(at: nu.Nu) -> nu.List:
        plane = nu.Str(at)
        return nu.List.of(plane, node_row(plane, parent_of(plane)))

    rows = nu.dict(planes.iter().filter(there).map(row).to_list())
    gone = planes.iter().filter(lambda p: there(p).not_()).to_list()
    return nu.Dict.of(rows=rows, gone=gone)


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


def _looks(arms: Arms, space: SpaceRef) -> nu.Nu:
    """The desk planes' rows in the space store, shipped again when a desk changes or a desk plane's chain or icon does.

    One chain watch per plane a desk links
    (:func:`~nuspace.utils.watch.follow_chain`): a rename, a removal, a
    restore or a move along its chain to root, or its own ``icon``. Every
    wake reads the rows whole (tens of planes) and ships only the rows that
    differ from the last shipped, and drops what went since: a write to a
    plane no desk links, or one that changes no row, ships nothing. A plane
    a desk lets go of stays in the store, which other surfaces may show it
    from.
    """

    def keep(last: nu.ObjectRef, dropped: nu.ObjectRef) -> nu.Nu:
        def got(held: nu.ObjectRef) -> nu.Nu:
            now = nu.Dict(held)
            rows, gone = nu.Dict(now["rows"]), nu.List(now["gone"])
            was = nu.Dict(last)
            fresh = nu.List(
                nu.list(rows.values())
                .iter()
                .filter(lambda r: nu.Dict(r) != was.get_item(nu.Dict(r)["id"], None))
                .to_list()
            )
            newly = nu.List(
                gone.iter().filter(lambda i: nu.List(dropped).contains(i).not_()).to_list()
            )
            shipped = nu.IfDo(fresh.len() > 0, space.set_nodes(fresh))
            drops = nu.IfDo(newly.len() > 0, space.drop_nodes(newly))
            return shipped >> drops >> last.set(rows) >> dropped.set(gone)

        ship = arms.guard(nu.let(got, held=atomic(looks())), "looks")

        def arm(at: nu.Nu) -> nu.Nu:
            plane = nu.Str(at)
            icon = Space.nodes[plane].icon.on_change()
            return arms.kept(follow_chain(chain_or_none(plane), ship, also=icon), "looks")

        linked = nu.Collect(nu.Unique(nu.Iter(nu.List(DeskPlanes(Web.desks.extract())))))
        each = nu.ReconcileLatestEach(atomic(nu.List(linked)), atomic(Web.desks.on_change()), arm)
        desked = nu.Reconcile(atomic(Web.desks.on_change()), ship)
        return nu.ParallelAsync(arms.kept(each, "looks"), arms.kept(desked, "looks"))

    return nu.let(keep, last=nu.Dict.create(), dropped=nu.List.create())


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

    def send_desks(held: nu.Dict) -> nu.Nu:
        return interactions.set_desks(desks, held, nu.list(held.keys()))

    shipped_desks = _ship(DesksView(Web.desks.extract()), send_desks)
    shipped_roles = _ship(Web.roles.extract(), lambda r: interactions.set_roles(desks, r))
    on_desks = atomic(Web.desks.on_change())
    return nu.ParallelAsync(
        arms.states("desks", [on_desks], shipped_desks),
        arms.states(
            "roles",
            [atomic(Web.roles.on_children_change()), atomic(Web.roles.on_descendants_change("*"))],
            shipped_roles,
        ),
        _looks(arms, space),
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
