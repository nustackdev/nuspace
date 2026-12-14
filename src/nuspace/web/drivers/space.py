"""The SpaceRef driver: every core op event of one tab, one arm each. Host only.

One event is one core op in one commit, whatever surface sent it, and
holds no logic of its own: the ops say what is allowed. A failure toasts
on the tab (:meth:`~nuspace.web.drivers._arms.Arms.event`). The browser
shows a rename and an icon before the answer comes; one refused also ships
the node's true row, read after the refusal, so the browser puts it right
with no rollback of its own.

The two asks, ``info`` and ``targets``, are read in one commit and
answered once under their token (:func:`~nuspace.web.refs.space.answer`).
``targets`` is a page: ``{before}`` asks the one past a cursor.

The store side, what the browser's space store holds, is fed by the
drivers that show things: a slot its plane and trail (:mod:`.slot`), a
CellFrame its cell (:mod:`.cellframe`), the sidebar its open branches
(:mod:`.sidebar`). This one only hears.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nuspace
from nuspace.cell import Cell
from nuspace.ops.brackets import atomic
from nuspace.shapes import Space
from nuspace.utils.tree import parent_of

from .. import ops as web
from ..ops import space as ops
from ..ops.info import info, node_row, store_id, targets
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


def _righted(space: SpaceRef, op: nu.Nu, node: nu.Str, parent: nu.Str) -> nu.Nu:
    """``op``, an edit the browser showed before sending; refused, the node's true row shipped, then the refusal raised on.

    The row is read in its own commit, after the refusal: what holds now.
    """
    row = nu.let(
        lambda held: space.set_nodes(nu.List.of(held)), held=atomic(node_row(node, parent))
    )
    shipped = nu.IfDo(atomic(Space.nodes.contains(node)), row)
    return nu.TryCatch(op, catch=lambda err: shipped >> nu.Raise(err))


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
        on(
            "rename",
            lambda ev: _righted(
                space,
                atomic(nuspace.cell.rename(_entry(ev), field_str(ev, "name"))),
                field_str(ev, "id"),
                store_id(field_str(ev, "parent")),
            ),
        ),
        on(
            "set_icon",
            lambda ev: _righted(
                space,
                atomic(nuspace.cell.set_icon(field_str(ev, "id"), field_str(ev, "icon"))),
                field_str(ev, "id"),
                parent_of(field_str(ev, "id")),
            ),
        ),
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
