"""``follow``: the nodes of the Runs that a program began, kept as the Runs are."""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nustd.kv as kv
from nucell.cell import Cell
from nucell.run import Here, Run
from nustd.ui.core import Write


if TYPE_CHECKING:
    from collections.abc import Callable

    from nustd.ui.core import Ref


__all__ = ["follow"]


def _last_runs(cells: nu.ListArg[str]) -> nu.Nu:
    """The last Run of each of ``cells``, among those this Run began."""
    begun = Run.from_id(Here.run).children()
    # In the order they began, so the last one of a cell stays.
    by_cell = nu.dict(begun.map(lambda run: nu.Tuple.of(run.cell, run)).to_list())

    def of_these(by_cell: nu.Ref) -> nu.Nu:
        last = nu.Dict(by_cell)
        ran = nu.List(cells).iter().filter(lambda cell: last.contains(cell))
        return ran.map(lambda cell: last[cell]).to_list()

    return kv.atomic(nu.let(of_these, by_cell=by_cell))


def follow(
    cells: nu.ListArg[str],
    change: nu.Nu,
    ref: Callable[[nu.Ref], Ref],
    *,
    props: Callable[[Cell], dict[str, object]] = lambda cell: {},
    props_change: Callable[[Cell], nu.Nu] = Cell.on_change,
) -> nu.Nu:
    """Keep a node for the last Run of each of ``cells``, among the Runs that this Run began.

    It writes ``cell``, ``state`` and ``error`` on it. What a Run drew stays when
    it ends well. When it fails all of it goes, and the node says why. When it
    is cancelled, another one begins, or its cell leaves, the node goes. It
    never ends by itself.

    Args:
        cells: The ids of the cells, read again on every ``change``.
        change: Tells that ``cells`` may have changed.
        ref: From the id of a Run to its node.
        props: What else to write on it, from its cell.
        props_change: Tells that ``props`` may have changed, from its cell. Left
            out, a change of its name, class or attributes does.
    """

    def one(id: nu.Ref) -> nu.Nu:
        run, node = Run.from_id(id), ref(id)
        cell = Cell.from_id(run.cell)
        state = run.exit.fallback("going")
        said = {"cell": run.cell, "state": state, "error": run.error.fallback(""), **props(cell)}
        # Not ``Dict.of``, as one of them may be called ``cls``.
        write = Write(node, nu.dict(nu.List.of(*(nu.Tuple.of(*one) for one in said.items()))))
        ended = {"failed": node.erase() >> write, "cancelled": node.erase()}
        shown = nu.Reconcile(
            nu.OnAny(run.on_change(), props_change(cell)), nu.SwitchDo(state, ended, write)
        )
        # The window may be gone by then.
        return nu.TryCatch(shown, finally_=nu.TryCatch(node.erase(), catch=nu.Noop()))

    begun = Run.from_id(Here.run).on_children_change()
    return nu.ReconcileLatestEach(_last_runs(cells), nu.OnAny(begun, change), one)
