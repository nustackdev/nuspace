"""``Connection``: the end of the pipe in the process that draws, and the session over it."""

from __future__ import annotations

import asyncio
import itertools
from contextlib import suppress
from typing import TYPE_CHECKING, Any

import nu
from nustd.ui.core import Frame, Session, encode
from nustd.ui.core.protocol import OP_REMOVE

from .wire import GONE, NOTIFY, OPEN, READ, REPLY, SEND, SUB, UNSUB, pack, receive, split


if TYPE_CHECKING:
    from collections.abc import Callable

    from nu.lang.runtime import Context
    from nustd.ui.core import Subscription


__all__ = ["Connection", "PipeSession", "PipeSubscription", "Place"]


class Connection(nu.Fabric):
    """One stream to a :class:`~.fabric.SessionPipe`, for every window drawn on over it.

    Bound under its address by :class:`~.brackets.ConnectedSession`. Replies are
    matched by request id, notifies by subscription id; both are read on the
    loop by one reader task. Async only.

    Args:
        address: ``host:port`` where the pipe listens.
    """

    async_only = True

    def __init__(self, address: str) -> None:
        self.address = address
        self._ids = itertools.count(1)
        self._replies: dict[int, asyncio.Future[Any]] = {}
        self._subs: dict[int, PipeSubscription] = {}
        self._gone: set[str] = set()
        self._writer: asyncio.StreamWriter | None = None
        self._task: asyncio.Task[None] | None = None
        self._closed = False

    async def asetup(self, ctx: Context) -> None:
        """Open the stream, or say plainly that nothing answers there."""
        host, port = split(self.address)
        try:
            reader, self._writer = await asyncio.open_connection(host, port)
        except OSError as exc:
            msg = f"No windows are served at {self.address}: is the server running? ({exc})"
            raise ConnectionError(msg) from exc
        self._task = asyncio.get_running_loop().create_task(self._read_loop(reader))

    async def acleanup(self) -> None:
        """Close the stream. What still waits for an answer raises."""
        self._shut(ConnectionError("session pipe closed"))
        if self._task is not None:
            self._task.cancel()
            with suppress(asyncio.CancelledError, Exception):
                await self._task
        if self._writer is not None:
            self._writer.close()
            with suppress(Exception):
                await self._writer.wait_closed()

    @property
    def is_open(self) -> bool:
        """Whether the stream still stands: the server may have closed it."""
        return not self._closed

    def _shut(self, error: Exception) -> None:
        self._closed = True
        for fut in self._replies.values():
            if not fut.done():
                fut.set_exception(error)
        self._replies.clear()
        self._subs.clear()

    # ---- outbound -----------------------------------------------------------

    def post(self, message: list[Any]) -> asyncio.StreamWriter:
        """Queue one message on the stream. Never waits."""
        writer = self._writer
        if self._closed or writer is None or writer.is_closing():
            msg = "session pipe closed"
            raise ConnectionError(msg)
        writer.write(pack(message))
        return writer

    async def apost(self, message: list[Any]) -> None:
        """Queue one message and wait for the stream to drain."""
        await self.post(message).drain()

    async def request(self, kind: str, *args: Any) -> Any:  # noqa: ANN401 -- the server's answer
        """Send ``kind(rid, *args)`` and wait for its reply."""
        rid = next(self._ids)
        fut: asyncio.Future[Any] = asyncio.get_running_loop().create_future()
        self._replies[rid] = fut
        try:
            await self.apost([kind, rid, *args])
            return await fut
        finally:
            self._replies.pop(rid, None)

    async def window(self, sid: str) -> dict[str, Any] | None:
        """What the server says of its connection ``sid``, as in :mod:`.wire`. ``None`` when it has none."""
        return await self.request(OPEN, sid)

    def live(self, sid: str) -> None:
        """Raise ``ConnectionError`` when the server said ``sid`` is gone."""
        if sid in self._gone:
            msg = f"No live connection for {sid!r}"
            raise ConnectionError(msg)

    def subscribe(self, sid: str, path: tuple[str, ...], event: str | None) -> PipeSubscription:
        """A subscription to ``path``'s notifies on ``sid``, asked of the server on first bind."""
        if self._closed:
            msg = "session pipe closed"
            raise ConnectionError(msg)
        self.live(sid)
        return PipeSubscription(self, next(self._ids), sid, path, event)

    def attach(self, sub: PipeSubscription) -> None:
        """Ask the server to forward ``sub``'s notifies."""
        self.post([SUB, sub.id, sub.sid, list(sub.path), sub.event])
        self._subs[sub.id] = sub

    def detach(self, sub: PipeSubscription) -> None:
        """Stop the server forwarding ``sub``'s notifies (idempotent)."""
        if self._subs.pop(sub.id, None) is None:
            return
        with suppress(ConnectionError):
            self.post([UNSUB, sub.id])

    # ---- inbound ------------------------------------------------------------

    async def _read_loop(self, reader: asyncio.StreamReader) -> None:
        error: Exception = ConnectionError("session pipe closed by the server")
        try:
            while True:
                message = await receive(reader)
                kind = message[0]
                if kind == NOTIFY:
                    sub = self._subs.get(message[1])
                    if sub is not None:
                        sub.fire(message[2])
                elif kind == GONE:
                    self._went(message[1])
                elif kind == REPLY:
                    fut = self._replies.get(message[1])
                    if fut is not None and not fut.done():
                        if message[2]:
                            fut.set_result(message[3])
                        else:
                            fut.set_exception(ConnectionError(message[3]))
        except (asyncio.IncompleteReadError, ConnectionError, OSError) as exc:
            error = ConnectionError(f"session pipe lost: {exc}")
        finally:
            self._shut(error)

    def _went(self, sid: str) -> None:
        """The server has no connection ``sid``: its subscriptions here closed, later calls on it raise."""
        self._gone.add(sid)
        for sub in [s for s in self._subs.values() if s.sid == sid]:
            sub.close()


class PipeSubscription:
    """A subscription living in the worker; the server only forwards its notifies.

    The server hears of it while it has a callback: the first ``bind`` sends
    ``sub`` with its event, the last ``unbind`` or a ``close`` sends ``unsub``.
    Callbacks are held in a list and matched by identity, and one that raises
    is dropped, the same contract as the server's own subscription.
    """

    def __init__(
        self,
        connection: Connection,
        sub_id: int,
        sid: str,
        path: tuple[str, ...],
        event: str | None,
    ) -> None:
        self.id = sub_id
        self.sid = sid
        self.path = path
        self.event = event
        self._connection = connection
        self._callbacks: list[Callable[[object], None]] = []
        self._closed = False

    def bind(self, cb: Callable[[object], None]) -> None:
        """Register ``cb`` to fire on every notify for this path."""
        if self._closed or any(cb is bound for bound in self._callbacks):
            return
        if not self._callbacks:
            self._connection.attach(self)
        self._callbacks.append(cb)

    def unbind(self, cb: Callable[[object], None]) -> None:
        """Drop a previously bound callback (idempotent)."""
        if not any(cb is bound for bound in self._callbacks):
            return
        self._callbacks = [bound for bound in self._callbacks if bound is not cb]
        if not self._callbacks:
            self._connection.detach(self)

    def close(self) -> None:
        """Stop the server forwarding; further ``bind`` calls no-op."""
        if self._closed:
            return
        self._closed = True
        self._callbacks = []
        self._connection.detach(self)

    def fire(self, payload: object) -> None:
        """Hand ``payload`` to every callback."""
        dead: list[Callable[[object], None]] = []
        for cb in tuple(self._callbacks):
            try:
                cb(payload)
            except Exception:
                dead.append(cb)
        if dead:
            self._callbacks = [cb for cb in self._callbacks if not any(cb is gone for gone in dead)]
            if not self._callbacks:
                self._connection.detach(self)


#: The way down to a place: each level's segment, type and props, as a frame's chain has it.
Place = tuple[tuple[str, str, dict[str, object]], ...]


class PipeSession(Session):
    """Window ``sid``, reached over a :class:`Connection` to its server.

    With a place, every path is taken from there. A frame that clears the whole
    tree, as ``ui.boot`` sends, clears what was drawn through this session and
    nothing else.
    """

    def __init__(self, connection: Connection, sid: str, at: Place = ()) -> None:
        self._connection = connection
        self._sid = sid
        self._at = at
        self._path = tuple(segment for segment, _, _ in at)
        #: The first segments drawn so far, in order.
        self._drawn: dict[str, None] = {}

    def _placed(self, frame: Frame) -> list[Frame]:
        if not self._at:
            return [frame]
        if frame.op == OP_REMOVE and not frame.ref:
            drawn, self._drawn = self._drawn, {}
            return [Frame(OP_REMOVE, ref=(*self._path, segment)) for segment in drawn]
        if frame.chain:
            self._drawn[frame.ref[0]] = None
        chain = (*self._at, *frame.chain) if frame.chain else ()
        ref = (*self._path, *frame.ref)
        return [Frame(frame.op, ref=ref, payload=frame.payload, id=frame.id, chain=chain)]

    async def send(self, frame: Frame) -> None:
        """Ship one frame. Lands on the socket in the order it was sent.

        Raises:
            ConnectionError: The server said the window is gone.
        """
        self._connection.live(self._sid)
        for placed in self._placed(frame):
            await self._connection.apost([SEND, self._sid, encode(placed)])
        # A drain with room in the buffer returns without suspending, so a run
        # drawing in a loop would hold the worker's loop until the buffer
        # fills. Yield once per frame: runs on one worker take turns.
        await asyncio.sleep(0)

    async def aread(self, path: tuple[str, ...], field: str | None = None) -> Any:  # noqa: ANN401 -- the browser's blob
        """Round trip read through the server to the browser, of ``field`` when named."""
        self._connection.live(self._sid)
        return await self._connection.request(READ, self._sid, [*self._path, *path], field)

    def subscribe(self, path: tuple[str, ...], event: str | None = None) -> Subscription:
        """Observe notify frames for ``path``; ``event`` is the one the browser is asked for."""
        return self._connection.subscribe(self._sid, (*self._path, *path), event)
