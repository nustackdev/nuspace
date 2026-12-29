"""How the last Run of each Cell does.

One listener for a window hears of every Run that begins or ends, in any Cell.
What happened before is read once, as a Cell comes into a list. The two may
overtake each other, so each says when its Run began and ended, and the browser
keeps what is newer.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nustd.kv as kv
from nucell.run import Run, Runs
from nucell.store import GOING
from nuspace.page import logged


if TYPE_CHECKING:
    from .refs import RunsRef


__all__ = ["follow_runs", "last_runs"]


def last_runs(cells: nu.ListArg[str]) -> nu.List:
    """The last Run of each of ``cells`` that ever ran, as :meth:`~.refs.RunsRef.tell` takes them."""

    def said(id: nu.Ref) -> nu.Nu:
        run = Run(id)
        return nu.Dict.of(
            cell=run.cell,
            state=run.state,
            began=run.started_at,
            ended=run.ended_at.fallback(None),
            error=run.error.fallback(""),
        )

    last = nu.List(cells).iter().map(lambda id: Runs.by_cell(id).last().fallback(""))
    return nu.List(kv.atomic(last.filter(lambda id: nu.Str(id) != "").map(said).to_list()))


def follow_runs(runs: RunsRef, body: nu.Nu) -> nu.Nu:
    """Tell ``runs`` of every Run that begins or ends, beside ``body``.

    It listens before ``body`` begins, so no Run falls between what that reads
    and what is heard here. It never ends by itself.
    """

    def tell(id: nu.Ref) -> nu.Nu:
        # The last one, as an older Run of the same Cell may end after it began.
        return logged(runs.tell(last_runs(nu.List.of(Run.from_id(id).cell))))

    return nu.let(
        lambda begun: nu.ParallelAsync(nu.ReactEvery(begun, tell), body),
        begun=Runs.on_by_state_change(GOING),
    )
