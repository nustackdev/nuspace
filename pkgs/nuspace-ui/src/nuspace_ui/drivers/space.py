"""The SpaceRef driver: every core op event of one tab, one arm each. Host only.

One event is one core op in one commit, whatever surface sent it, and
holds no logic of its own: the ops say what is allowed. A failure toasts
on the tab (:meth:`~nuspace.web.drivers._arms.Arms.event`). The browser
shows a rename and an icon before the answer comes; one refused also ships
the true row (the entry's for a rename, the node's for an icon), read after
the refusal, so the browser puts it right with no rollback of its own.

The two asks, ``info`` and ``targets``, are read in one commit and
answered once under their token (:func:`~nuspace.web.refs.space.answer`).
``targets`` is a page: ``{before}`` asks the one past a cursor.

The store side, what the browser's space store holds, is fed by the rows
the tab watches (:mod:`.rows`, which hears ``watch``) and the sidebar's
open branches (:mod:`.sidebar`). This one only hears the ops.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nuspace
from nuspace.cell import Cell
from nuspace.ops.brackets import atomic
from nuspace.shapes import Space

from .. import ops as web
from ..ops import space as ops
from ..ops.info import entry_row, info, node_row, permalink, store_id, targets
from ._arms import Arms, field_ids, field_opt, field_str, placed


if TYPE_CHECKING:
    from collections.abc import Callable

    from nustd.ui.core import Ref

    from ..refs.space import SpaceRef


__all__ = ["space_feed"]


def _entry(ev: nu.Nu) -> Cell:
    """The node an entry event names: ``id`` as reached through ``parent``."""
    return Cell.from_entry(store_id(field_str(ev, "parent")), field_str(ev, "id"))


def _created(arms: Arms, ev: nu.Nu) -> nu.Nu:
    """A ``create``: made at its anchor in one commit, then the tab told under its token."""

    def make(id_into: nu.Ref, name_into: nu.Ref) -> nu.Nu:
        def at(**anchor: nu.Str) -> nu.Nu:
            return ops.create(
                field_str(ev, "kind"),
                field_str(ev, "parent"),
                field_opt(ev, "spec"),
                field_opt(ev, "name"),
                id_into=id_into,
                name_into=name_into,
                **anchor,
            )

        return placed(ev, at)

    return arms.created(field_str(ev, "token"), make)


def _righted(
    space: SpaceRef, op: nu.Nu, node: nu.Str, table: str, key: nu.Str, read: nu.Nu
) -> nu.Nu:
    """``op``, an edit the browser showed before sending; refused, the true row shipped, then the refusal raised on.

    ``read`` is the row of ``key`` in ``table``, both read in one commit of
    their own, after the refusal: what holds now. Whether the tab watches that key or
    not, the row it showed is put right.
    """

    def ship(held: nu.ObjectRef) -> nu.Nu:
        pair = nu.List(held)
        listed = space.set_rows(table, nu.dict(nu.List.of(pair)))
        return nu.IfDo(nu.Object(pair[1]).is_(None).not_(), listed)

    read_pair = atomic(nu.List.of(key, read))
    shipped = nu.IfDo(atomic(Space.nodes.contains(node)), nu.let(ship, held=read_pair))
    return nu.TryCatch(op, catch=lambda err: shipped >> nu.Raise(err))


def _renamed(space: SpaceRef, ev: nu.Nu) -> nu.Nu:
    """A ``rename`` of one entry; refused, that entry's row put right."""
    node, parent = field_str(ev, "id"), store_id(field_str(ev, "parent"))
    key = permalink(nu.List.of(parent, node))
    op = atomic(nuspace.cell.rename(_entry(ev), field_str(ev, "name")))
    return _righted(space, op, node, "entries", key, entry_row(key))


def _iconed(space: SpaceRef, ev: nu.Nu) -> nu.Nu:
    """A ``set_icon`` of one node; refused, its node row put right."""
    node = field_str(ev, "id")
    op = atomic(nuspace.cell.set_icon(node, field_str(ev, "icon")))
    return _righted(space, op, node, "nodes", node, node_row(node))


def _asked(space: SpaceRef, ev: nu.Nu, read: nu.Nu) -> nu.Nu:
    """An ask: ``read`` in one commit, answered once under the event's token."""
    token = field_str(ev, "token")
    return nu.let(lambda held: space.answer(token, nu.Object(held)), held=atomic(read))


def space_feed(space: SpaceRef, sid: nu.StrArg, toasts: Ref) -> nu.Nu:
    """The core op events of one tab, live, as one term. Never ends.

    Args:
        space: The shell's SpaceRef.
        sid: The tab, whose row must exist before this runs.
        toasts: The tab's toast ref, where a failed event shows and a create answers.
    """
    arms = Arms("space", toasts)

    def on(name: str, body: Callable[[nu.Nu], nu.Nu]) -> nu.Nu:
        return arms.event(name, space.on(name), body)

    def asked(ev: nu.Nu) -> nu.Nu:
        node = field_str(ev, "id")
        read = info(sid, field_opt(ev, "slot"), node, field_opt(ev, "parent"))
        return _asked(space, ev, read)

    return nu.ParallelAsync(
        # NodeActions
        on("create", lambda ev: _created(arms, ev)),
        on("rename", lambda ev: _renamed(space, ev)),
        on("set_icon", lambda ev: _iconed(space, ev)),
        on(
            "remove",
            lambda ev: atomic(ops.remove(field_ids(ev, "ids"), field_str(ev, "parent"))),
        ),
        on(
            "restore",
            lambda ev: atomic(ops.restore(field_ids(ev, "ids"), field_str(ev, "parent"))),
        ),
        on(
            "move",
            lambda ev: placed(ev, lambda **at: atomic(nuspace.cell.move(_entry(ev), **at))),
        ),
        on(
            "transfer",
            lambda ev: placed(
                ev,
                lambda **at: atomic(
                    nuspace.cell.transfer(_entry(ev), store_id(field_str(ev, "to")), **at)
                ),
            ),
        ),
        # ProgActions
        on("set_prog", lambda ev: ops.set_prog(field_str(ev, "id"), field_str(ev, "source"))),
        on(
            "set_classes",
            lambda ev: atomic(
                nuspace.cell.set_classes(field_str(ev, "id"), field_ids(ev, "classes"))
            ),
        ),
        # RunActions
        on(
            "restart",
            lambda ev: web.restart_cell(sid, field_str(ev, "slot"), field_str(ev, "id")),
        ),
        # InfoActions
        on("info", asked),
        on("targets", lambda ev: _asked(space, ev, targets(field_opt(ev, "before")))),
    )
