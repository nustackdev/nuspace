"""What the process backends share: carriers of a ``nustd.pool`` mp pool, a cell run's body run on one.

Both sit on the pool, unchanged: a worker is a carrier the backend holds
(the pool's ``launch``), a warm spare when the pool keeps some (a cold
launch when there is none). They differ in placement, and in how a body
runs on the worker:

- ``mp``: one cell run per worker, so the body is a blocking request on it
  (the pool's teleport), its arm living as long as the body does.
- ``async``: every cell run of a plane run on one worker. A carrier runs one
  run at a time, so the body goes into the tasks pool every worker holds
  (:data:`CELLS_TAG`, see ``nuspace.space.blocks.workers``) with a short
  request, and is read back the same way until it ends (:class:`~.async_.AsyncBackend`).

Books: the kernel's worker id to the pool's carrier handle, which is also
the worker's handle (pid, pgid and the process start time are on it, what
a reap by handle needs). A worker that dies surfaces as ``CarrierGone`` on
every request pending there, with its exit code: every cell run on it. Its
``cause`` says whose end it was: ``stopped`` or ``killed`` is the pool's own
doing, so the backend letting go and no loss; anything else (``crashed``,
an outside signal included) is a loss, reported with the exit code.
Letting go is the pool's ``stop``: the worker tears down within the pool's
grace, killed if it will not.
"""

from __future__ import annotations

import contextlib
from typing import TYPE_CHECKING

from nustd.pool import Cancelled, CarrierGone, UnknownHandle, let_go
from nustd.pool.pools.mp import ProcessPool

from .base import Backend


if TYPE_CHECKING:
    import nu
    from nu.lang.runtime import Context
    from nustd.pool import CarrierHandle


__all__ = ["CELLS_TAG", "PoolBackend"]


#: The tag of the tasks pool every worker holds, for cell runs sharing it.
CELLS_TAG = "nuspace.cells"


class PoolBackend(Backend):
    """A backend whose workers are carriers of a ``nustd.pool`` mp pool. Subclass for placement.

    Opened inside the pool, so it is there to take from and to stop into,
    and closed before it. Async only: the pool it drives is.
    """

    async_only = True

    def __init__(self) -> None:
        self._pool: ProcessPool | None = None
        # The kernel's worker id to the pool's carrier handle.
        self._workers: dict[str, CarrierHandle] = {}

    # --- lifecycle -------------------------------------------------------

    async def asetup(self, ctx: Context) -> None:
        """Take the pool."""
        try:
            self._pool = ctx.get(ProcessPool)
        except LookupError:
            msg = f"{type(self).__name__} needs a ProcessPool bound around it"
            raise RuntimeError(msg) from None

    async def acleanup(self) -> None:
        """Forget every worker: the pool's close, right after, stops them all at once."""
        self._workers = {}

    # --- books -----------------------------------------------------------

    def _require_pool(self) -> ProcessPool:
        if self._pool is None:
            msg = f"{type(self).__name__} was used before its bracket opened"
            raise RuntimeError(msg)
        return self._pool

    def _carrier(self, worker: str, cell_run: str) -> CarrierHandle:
        """The worker's carrier.

        Raises:
            RuntimeError: The worker is not on the books: never launched,
                gone, or let go.
        """
        carrier = self._workers.get(worker)
        if carrier is None:
            msg = f"Worker {worker} is not up: it died, or was let go, before cell run {cell_run}"
            raise RuntimeError(msg)
        return carrier

    async def _gone(self, worker: str, carrier: CarrierHandle, exc: CarrierGone | None) -> str:
        """A worker gone: nothing when the pool ended it, else off the books and why.

        ``exc`` is what the request raised, None when the pool no longer keeps
        the carrier's record. Its cause and code are None only when the pipe
        closed before the process was reaped; then the exit is awaited,
        bounded by the pool's grace.
        """
        cause, code = (exc.cause, exc.exitcode) if exc is not None else (None, None)
        if exc is not None and cause is None:
            pool = self._require_pool()
            with contextlib.suppress(UnknownHandle):
                status = await pool.await_exit(carrier, pool.grace)
                cause, code = status.cause, status.exitcode
        if let_go(cause):
            return ""
        self._workers.pop(worker, None)
        return f"Worker exited: {code}"

    def _stopping(self, carrier: CarrierHandle) -> bool:
        """Whether the pool is ending the carrier, or has: a stop or kill under way, or done."""
        with contextlib.suppress(UnknownHandle):
            return self._require_pool().status(carrier).state in ("stopping", "ended")
        return False

    # --- Backend -----------------------------------------------------------

    async def alaunch(self, worker: str) -> dict[str, object]:
        """A carrier for ``worker``: a spare when the pool has one, else a cold launch. Its handle."""
        carrier = await self._require_pool().alaunch()
        self._workers[worker] = carrier
        return dict(carrier)

    async def arun(self, worker: str, cell_run: str, body: nu.Nu) -> str:
        """Run the body on the worker's carrier, until it ends.

        Cancelled, the pool cancels the body where it runs.

        Raises:
            RuntimeError: The worker is not on the books: never launched,
                gone, or let go.
        """
        carrier = self._carrier(worker, cell_run)
        try:
            await self._require_pool().ateleport(body, carrier)
        except CarrierGone as exc:
            return await self._gone(worker, carrier, exc)
        except UnknownHandle:
            # The pool no longer keeps the carrier's record.
            return await self._gone(worker, carrier, None)
        except Cancelled:
            # A stop's SIGINT rung reached a body that would not end politely.
            if self._stopping(carrier):
                return ""
            raise
        return ""

    async def astop(self, worker: str) -> None:
        """The pool's stop: torn down within its grace, killed if it will not end."""
        carrier = self._workers.pop(worker, None)
        if carrier is not None:
            with contextlib.suppress(UnknownHandle):
                await self._require_pool().astop(carrier)

    async def akill(self, worker: str) -> None:
        """The pool's kill: SIGKILL to the carrier's process group, now."""
        carrier = self._workers.pop(worker, None)
        if carrier is not None:
            with contextlib.suppress(UnknownHandle):
                await self._require_pool().akill(carrier)
