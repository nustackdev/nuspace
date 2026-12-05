"""A body's stdout and stderr, captured where it runs, line by line.

Many cell runs share one worker process and one ``sys.stdout``, so lines
are told apart by a contextvar: :class:`Captured` sets it to
the cell run's own :class:`RunOut` around the body, every task the body
starts inherits it, and a tee on ``sys.stdout`` and ``sys.stderr`` appends
what is written while it is set. ``nu.Print`` falls back to
``sys.stdout``, so it lands too.

What it misses: writes from threads that did not copy the context (a
library's own thread pool), and output of C extensions writing to fd 1
directly. Those still reach the worker's real stdout, but not ``out``.

``CellRun.out`` is a ring in the store that keeps the last
:data:`~nuspace.shapes.run.OUT_CAP` entries, one writer: the cell
run's own body. So a :class:`RunOut` only holds the lines not written yet,
and each flush appends those to the ring: :func:`has_out` says there are
some, :func:`take_out` takes them.
"""

from __future__ import annotations

import contextlib
import contextvars
import sys
import threading
import time
from collections import deque
from contextlib import asynccontextmanager, contextmanager
from typing import TYPE_CHECKING

import nu
from nu.context import Fabric, FabricRef
from nu.lang import Bracket, ScalarAction
from nuspace.shapes.run import OUT_CAP


if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Iterator

    from nu.lang.runtime import Context


__all__ = [
    "STDERR",
    "STDOUT",
    "Captured",
    "RunOut",
    "RunOutRef",
    "current",
    "has_out",
    "install",
    "take_out",
]


#: The stream names an entry carries.
STDOUT = "stdout"
STDERR = "stderr"

#: The cell run whose output this task writes, None outside one.
current: contextvars.ContextVar[RunOut | None] = contextvars.ContextVar(
    "nuspace_run_out", default=None
)
_INSTALL = threading.Lock()


class RunOut(Fabric):
    """One cell run's output not yet in the store. Thread safe.

    Entries are ``[ts, stream, text]``, one per line, the shape of a
    ``CellRun.out`` entry. A write without a newline waits for the rest of
    its line, or for the final take. Holds at most
    :data:`~nuspace.shapes.run.OUT_CAP` entries, as the ring does: past
    it the oldest drop before they are ever written.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._pending: deque[list] = deque(maxlen=OUT_CAP)
        self._partial: dict[str, str] = {}

    def write(self, stream: str, text: str) -> None:
        """Append ``text`` written to ``stream``, split into lines."""
        with self._lock:
            pending = self._partial.pop(stream, "") + text
            *lines, rest = pending.split("\n")
            now = time.time()
            self._pending.extend([now, stream, line] for line in lines)
            if rest:
                self._partial[stream] = rest

    def note(self, stream: str, text: str) -> None:
        """Append ``text`` as one entry, whatever it holds."""
        with self._lock:
            self._pending.append([time.time(), stream, text])

    @property
    def pending(self) -> bool:
        """Whether a whole line came in since the last take."""
        with self._lock:
            return bool(self._pending)

    def take(self, *, final: bool = False) -> list[list]:
        """The entries not taken yet, oldest first. With ``final``, unfinished lines too."""
        with self._lock:
            if final:
                now = time.time()
                self._pending.extend([now, s, t] for s, t in self._partial.items())
                self._partial.clear()
            taken = list(self._pending)
            self._pending.clear()
            return taken


class _Tee:
    """Stands in for ``sys.stdout`` or ``sys.stderr``: writes through, and to the current cell run."""

    def __init__(self, stream: str, real: object) -> None:
        self._stream = stream
        self._real = real

    def write(self, text: str) -> int:
        out = current.get()
        if out is not None:
            out.write(self._stream, text)
        return self._real.write(text)  # type: ignore[attr-defined]

    def __getattr__(self, name: str) -> object:
        return getattr(self._real, name)


def install() -> None:
    """Put the tee on this process's ``sys.stdout`` and ``sys.stderr``. Idempotent."""
    with _INSTALL:
        if not isinstance(sys.stdout, _Tee):
            sys.stdout = _Tee(STDOUT, sys.stdout)  # type: ignore[assignment]
        if not isinstance(sys.stderr, _Tee):
            sys.stderr = _Tee(STDERR, sys.stderr)  # type: ignore[assignment]


class RunOutRef(FabricRef):
    """The :class:`RunOut` bound on the context. NULL outside a run."""

    fabric = RunOut


class Captured(Bracket):
    """Capture the body's output into a fresh :class:`RunOut`, bound on the context.

    A bracket for ``nu.With``; custom: it tees the process's stdout. Only
    meaningful on a loop: the contextvar follows tasks, and a sync body
    offloaded to a thread follows only if the thread copied the context
    (nu's own pool does).
    """

    @contextmanager
    def _open(self, ctx: Context) -> Iterator[Context]:
        """Sync form: bind the buffer, attribute nothing."""
        yield ctx.bind(RunOut, RunOut())

    @asynccontextmanager
    async def _aopen(self, ctx: Context) -> AsyncIterator[Context]:
        """Tee the process, point the contextvar at a fresh buffer, bind it."""
        install()
        held = RunOut()
        token = current.set(held)
        try:
            yield ctx.bind(RunOut, held)
        finally:
            with contextlib.suppress(ValueError):
                current.reset(token)


def has_out() -> nu.Bool:
    """Whether the run or exec has whole lines not written yet. False outside one."""
    return nu.Bool(nu.GetAttr(RunOutRef(), "pending", False))


def _take(held: object, extra: object, *, final: object) -> list:
    if not isinstance(held, RunOut):
        return []
    if extra:
        held.note(STDERR, str(extra))
    return held.take(final=bool(final))


#: Takes from the buffer and marks it taken: host, as it drains a Python buffer.
_TakeOut = nu.host(_take, name="TakeOut", base=ScalarAction, mutates=frozenset({0}))


def take_out(extra: nu.StrArg = "", *, final: nu.BoolArg = False) -> nu.List:
    """The output not written yet, what ``Run.out`` or ``Exec.out`` is extended with. Marks it taken.

    Args:
        extra: Text appended first as one stderr entry, eg a traceback. ""
            appends nothing.
        final: Take unfinished lines too.

    Yields:
        A list of ``[ts, stream, text]``, ``[]`` outside a run.
    """
    return nu.List(_TakeOut(RunOutRef(), extra, final=final))
