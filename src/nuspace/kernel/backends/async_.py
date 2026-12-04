"""The ``async`` backend: one worker per plane run, every cell run a task in it.

The plane run takes one pool carrier before its first cell run, every cell
run runs in it, and the plane run's end lets it go. The cells share one
process: cheap, and one cell crashing the process takes its siblings with it.

A carrier runs one run at a time, so a cell run is not a request on the
carrier itself: each is a run of the tasks pool the worker holds
(:data:`~.pool.CELLS_TAG`), dispatched there by a short request, its end
read back by short requests too (its status, every :data:`POLL_MAX` seconds
at most). Cancelling the arm, or letting the worker go, cancels the cell
runs on it at once, as each was its own task in the worker before.
"""

from __future__ import annotations

import asyncio
import contextlib
from typing import TYPE_CHECKING

import nu
from nustd.pool import CarrierGone, PoolError, RunHandle, UnknownHandle
from nustd.pool.pools import tasks

from .base import PER_PLANE_RUN
from .pool import CELLS_TAG, PoolBackend


if TYPE_CHECKING:
    from nustd.pool import CarrierHandle


__all__ = ["NAME", "POLL_MAX", "POLL_MIN", "AsyncBackend"]


#: The name it is registered under.
NAME = "async"

#: Seconds between two reads of a cell run's status: the first wait, doubled
#: after every read, at most the last.
POLL_MIN = 0.005
POLL_MAX = 0.1

_CELLS = tasks.Pool(CELLS_TAG)


def _handle(inner: RunHandle) -> nu.Literal:
    """A cell run's handle as a term, a fresh one per evaluation."""
    return nu.Literal(factory=RunHandle, **inner)


class AsyncBackend(PoolBackend):
    """One pool carrier per plane run, shared by all of its cell runs, each a task in it."""

    placement = PER_PLANE_RUN

    def __init__(self) -> None:
        super().__init__()
        # The cell runs live on each worker, by the kernel's worker id: their tasks pool handles.
        self._cells: dict[str, set[str]] = {}
        self._handles: dict[str, RunHandle] = {}
        # Cancels sent on their own, kept until done.
        self._sending: set[asyncio.Task] = set()

    async def acleanup(self) -> None:
        """Forget every worker and cell run: the pool's close, right after, stops them all."""
        await super().acleanup()
        self._cells, self._handles = {}, {}

    # --- cell runs in the worker's tasks pool ------------------------------

    async def _cancel(self, carrier: CarrierHandle, inner: RunHandle) -> None:
        """Cancel one cell run in its worker. A worker gone, or a run ended, is nothing."""
        with contextlib.suppress(PoolError):
            await self._require_pool().ateleport(_CELLS.cancel(_handle(inner)), carrier)

    def _cancel_later(self, carrier: CarrierHandle, dispatched: asyncio.Future) -> None:
        """Once the dispatch a cancelled arm left behind yields its handle, cancel that run."""

        def landed(fut: asyncio.Future) -> None:
            if fut.cancelled() or fut.exception() is not None:
                return
            task = asyncio.ensure_future(self._cancel(carrier, fut.result()))
            self._sending.add(task)
            task.add_done_callback(self._sending.discard)

        dispatched.add_done_callback(landed)

    async def _ended(self, carrier: CarrierHandle, inner: RunHandle) -> object:
        """Wait until the cell run ended in the worker; its status then."""
        pool, wait = self._require_pool(), POLL_MIN
        while True:
            status = await pool.ateleport(_CELLS.status(_handle(inner)), carrier)
            if not status.alive:
                return status
            await asyncio.sleep(wait)
            wait = min(wait * 2, POLL_MAX)

    # --- Backend -----------------------------------------------------------

    async def arun(self, worker: str, cell_run: str, body: nu.Nu) -> str:
        """Run the body as a task in the worker, until it ends.

        Cancelled, the body is cancelled where it runs. What the body raised
        is raised here.

        Raises:
            RuntimeError: The worker is not on the books: never launched,
                gone, or let go.
        """
        carrier = self._carrier(worker, cell_run)
        pool = self._require_pool()
        try:
            dispatched = asyncio.ensure_future(pool.ateleport(_CELLS.dispatch(body), carrier))
            try:
                inner = await asyncio.shield(dispatched)
            except asyncio.CancelledError:
                self._cancel_later(carrier, dispatched)
                raise
            self._cells.setdefault(worker, set()).add(inner.id)
            self._handles[inner.id] = inner
            try:
                status = await self._ended(carrier, inner)
            except asyncio.CancelledError:
                await asyncio.shield(self._cancel(carrier, inner))
                raise
            finally:
                self._cells.get(worker, set()).discard(inner.id)
                self._handles.pop(inner.id, None)
        except CarrierGone as exc:
            return await self._gone(worker, carrier, exc)
        except UnknownHandle:
            # The pool no longer keeps the carrier's record.
            return await self._gone(worker, carrier, None)
        if status.exit == "failed" and status.error is not None:
            raise status.error
        return ""

    async def astop(self, worker: str) -> None:
        """Cancel every cell run on the worker, then the pool's stop."""
        carrier = self._workers.get(worker)
        live = [self._handles[i] for i in self._cells.pop(worker, ()) if i in self._handles]
        if carrier is not None and live:
            await asyncio.gather(*(self._cancel(carrier, inner) for inner in live))
        await super().astop(worker)

    async def akill(self, worker: str) -> None:
        """The pool's kill: its cell runs go with it."""
        self._cells.pop(worker, None)
        await super().akill(worker)
