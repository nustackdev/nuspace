"""The SpaceRef driver: every core op event of one tab, one arm each. Host only.

One event is one core op in one commit, whatever surface sent it, and
holds no logic of its own: the ops say what is allowed. A failure toasts
on the tab (:meth:`~nuspace.web.drivers._arms.Arms.event`). ``shown`` is the
one event that writes no space: it is a slot's subscription, kept on the
slot (``Slot.shown``), what the CellFrame driver feeds
(:mod:`.cellframe`).

The two asks, ``info`` and ``targets``, are read in one commit and
answered once under their token (:func:`~nuspace.web.refs.space.answer`).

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

from .. import ops as web
from ..ops import space as ops
from ..ops.info import info, store_id, targets
from ._arms import Arms, field_ids, field_opt, field_str, placed


if TYPE_CHECKING:
    from collections.abc import Callable

    from nustd.ui.core import Ref

    from ..refs.space import SpaceRef


__all__ = ["space_feed"]


def _entry(ev: nu.Nu) -> Cell:
    """The node an entry event names: ``id`` as reached through ``parent``."""
    return Cell.from_entry(store_id(field_str(ev, "parent")), field_str(ev, "id"))


def _created(arms: Arms, sid: nu.StrArg, ev: nu.Nu) -> nu.Nu:
    """A ``create``: made, put at its anchor when one is given, then the tab told under its token."""
    parent = field_str(ev, "parent")

    def make(id_into: nu.Ref, name_into: nu.Ref) -> nu.Nu:
        return ops.create(
            field_str(ev, "kind"),
            parent,
            field_opt(ev, "spec"),
            field_opt(ev, "name"),
            id_into=id_into,
            name_into=name_into,
        )

    def put(made: nu.Str) -> nu.Nu:
        at = Cell.from_entry(store_id(parent), made)
        return placed(ev, lambda **a: atomic(nuspace.cell.move(at, **a)), end=nu.Noop())

    return arms.created(sid, field_str(ev, "token"), make, put)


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
        on("create", lambda ev: _created(arms, sid, ev)),
        on(
            "rename",
            lambda ev: atomic(nuspace.cell.rename(_entry(ev), field_str(ev, "name"))),
        ),
        on(
            "set_icon",
            lambda ev: atomic(nuspace.cell.set_icon(field_str(ev, "id"), field_str(ev, "icon"))),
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
        on("targets", lambda ev: _asked(space, ev, targets())),
        on(
            "shown",
            lambda ev: atomic(web.set_shown(sid, field_str(ev, "slot"), field_ids(ev, "ids"))),
        ),
    )
