"""``show``: the Cell itself, whatever it is and whether or not its Spec can be loaded."""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nustd.kv as kv
from nucell.cell import Cell
from nustd.ui.core import Write

from .look import look, on_trail_change, trail
from .runs import last_runs


if TYPE_CHECKING:
    from .refs import CellsRef, RunsRef


__all__ = ["show"]


#: The most that shows of the args, and of the value of an attribute.
_ARGS, _VALUE = 4000, 300


@nu.host
def _Cut(value: object, most: int) -> str:  # noqa: N802
    text = str(value)
    return text if len(text) <= most else text[:most] + "…"


def show(id: nu.StrArg, cells: CellsRef, runs: RunsRef) -> nu.Nu:
    """Show the Cell ``id`` for as long as this runs, also as it changes. Its children are a :func:`~.branch.branch`."""
    cell, node = Cell.from_id(id), cells[id]
    attributes = (
        cell.attributes.items()
        .iter()
        .map(lambda one: nu.Tuple.of(nu.Tuple(one)[0], _Cut(nu.Tuple(one)[1], _VALUE)))
    )
    said = {
        **look(cell),
        "trail": trail(cell),
        "cls": cell.cls,
        "version": cell.version.fallback(""),
        "attributes": attributes.to_list(),
        "args": _Cut(cell.args.fallback(""), _ARGS),
    }
    # Not ``Dict.of``, as one of them is called ``cls``.
    read = kv.atomic(nu.dict(nu.List.of(*(nu.Tuple.of(*one) for one in said.items()))))
    shown = nu.Reconcile(on_trail_change(cell), Write(node, read))
    # The window may be gone by then.
    gone = nu.TryCatch(node.erase(), catch=nu.Noop())
    return nu.TryCatch(runs.tell(last_runs(nu.List.of(id))) >> shown, finally_=gone)
