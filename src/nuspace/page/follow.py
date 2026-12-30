"""``follow``: the nodes of the Runs that a program began, kept as the Runs are."""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nustd.itertools as it
from nucell.cell import Cell
from nucell.run import Here, Run, Runs
from nustd.ui.core import Write


if TYPE_CHECKING:
    from collections.abc import Callable

    from nustd.ui.core import Ref


__all__ = ["follow"]


def _last_run(cell: nu.Ref) -> Run:
    """The last Run of ``cell`` among those this Run began. None when there is none."""
    me = Run.from_id(Here.run)
    # It began none before it began itself, so what is older is not read.
    since = it.takewhile(
        lambda id: Run(id).started_at >= me.started_at, Runs.by_cell(cell, reverse=True)
    )
    # Another window may run the same Cell.
    return Runs(since).filter(lambda run: run.parent() == Here.run).first()


def _on_own_change(cell: Cell, body: nu.Nu, change: nu.Nu) -> nu.Nu:
    return nu.Reconcile(nu.OnAny(change, cell.on_change()), body)


def follow(
    cells: nu.ListArg[str],
    change: nu.Nu,
    ref: Callable[[nu.Ref], Ref],
    *,
    props: Callable[[Cell], dict[str, object]] = lambda cell: {},
    props_follow: Callable[..., nu.Nu] = _on_own_change,
) -> nu.Nu:
    """Keep a node for the last Run of each of ``cells``, among the Runs that this Run began.

    It writes ``cell``, ``state`` and ``error`` on it. What a Run drew stays when
    it ends well. When it fails all of it goes, and the node says why. When it
    is cancelled, another one begins, or its Cell leaves, the node goes. It
    never ends by itself.

    Args:
        cells: The ids of the Cells, read again on every ``change``.
        change: Tells that ``cells`` may have changed.
        ref: From the id of a Run to its node.
        props: What else to write on it, from its Cell.
        props_follow: Runs what writes them now and each time they may have changed:
            from its Cell, that term, and a change to listen to beside. Left out,
            again on a change of its name, class or attributes.
    """

    def one(id: nu.Ref) -> nu.Nu:
        run, node = Run.from_id(id), ref(id)
        cell = Cell.from_id(run.cell)
        state = run.state
        said = {"cell": run.cell, "state": state, "error": run.error.fallback(""), **props(cell)}
        # Not ``Dict.of``, as one of them may be called ``cls``.
        write = Write(node, nu.dict(nu.List.of(*(nu.Tuple.of(*one) for one in said.items()))))
        ended = {"failed": node.erase() >> write, "cancelled": node.erase()}
        shown = props_follow(cell, nu.SwitchDo(state, ended, write), run.on_change())
        # The window may be gone by then.
        return nu.TryCatch(shown, finally_=nu.TryCatch(node.erase(), catch=nu.Noop()))

    def last(cell: nu.Ref) -> nu.Nu:
        return nu.ReconcileLatest(_last_run(cell), Runs.on_by_cell_change(cell), one)

    return nu.ReconcileLatestEach(cells, change, last)
