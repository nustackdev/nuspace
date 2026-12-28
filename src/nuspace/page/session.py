"""One window, as another process reaches it: the client half of the session pipe.

A Page runs in a process of its own, so what it and its Blocks draw crosses
one. The two ends talk over a frame pipe: one TCP stream per worker process,
length-prefixed msgpack messages, every window multiplexed over it by sid.

- **here**: :class:`ConnectedSession` binds a :class:`PipeSession` for window
  ``sid``, a :class:`Session` whose every call is a message on the worker's one
  pipe. It may have a place in the tree of the window, and then all it draws
  lands inside that. This module loads no web server.
- **beside the server**: :mod:`nuspace.web.pipe`, a router between the pipe and
  the server's book of windows. This module holds the wire both speak.

**Why a pipe and not a proxy.** Both ends are asyncio loops, and the server's
is the one every browser socket lives on. A proxy is a blocking call: a
browser edit firing into the worker would block the server's loop while the
worker, drawing in answer, needs that same loop. Here nothing blocks and
nothing calls back: the server only reads and writes messages, the worker owns
its subscriptions, and a notify is one message.

Messages, each a msgpack array whose first item is the kind:

- worker -> server: ``open(rid, sid)``, ``send(sid, frame)``,
  ``read(rid, sid, path, field)``, ``sub(id, sid, path, event)``, ``unsub(id)``
- server -> worker: ``reply(rid, ok, value)``, ``notify(id, payload)``,
  ``gone(sid)``

``gone`` says the server has no connection ``sid`` any more: answered to a
``send`` or a ``sub`` that names it. The worker closes its subscriptions on
that sid, and every later ``send``, ``read`` or ``sub`` on it raises
``ConnectionError``, so a run drawing on a tab that went fails at its next
draw instead of drawing into nothing. The server never lets one worker's
unread messages pile up past :data:`_MAX_MESSAGE`: past it, it cuts that
worker's stream, whose runs fail with ``session pipe lost``.

``frame`` is a frame already encoded the way the browser reads it. ``field``
and ``event`` are a string or nil, as the session ABC takes them.

**Watches.** The browser only sends the events someone listens to, and the
server's own session counts the listeners. The pipe adds no counting: a
subscription goes over as ``sub`` when its first callback binds and as
``unsub`` when its last one unbinds or it closes, and the server binds and
closes a real one for it.
"""

from __future__ import annotations

import asyncio
import itertools
import struct
from contextlib import asynccontextmanager, contextmanager, suppress
from typing import TYPE_CHECKING, Any, ClassVar

import msgpack

import nu
from nustd.ui.core.protocol import OP_REMOVE, Frame, encode
from nustd.ui.core.session import Session


if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable, Iterator, Sequence

    from nu.lang.runtime import Context
    from nustd.ui.core.session import Subscription


__all__ = [
    "ConnectedSession",
    "PipeSession",
]


_OPEN = "open"
_SEND = "send"
_READ = "read"
_SUB = "sub"
_UNSUB = "unsub"
_REPLY = "reply"
_NOTIFY = "notify"
_GONE = "gone"

_HEADER = struct.Struct("!I")
_MAX_MESSAGE = 16 * 1024 * 1024


def _split(address: str) -> tuple[str, int]:
    host, _, port = address.rpartition(":")
    return host or "127.0.0.1", int(port)


def _pack(message: list[Any]) -> bytes:
    body = msgpack.packb(message, use_bin_type=True)
    return _HEADER.pack(len(body)) + body


async def _receive(reader: asyncio.StreamReader) -> list[Any]:
    """The next message, or ``IncompleteReadError`` once the stream ends."""
    (size,) = _HEADER.unpack(await reader.readexactly(_HEADER.size))
    if size > _MAX_MESSAGE:
        msg = f"pipe message of {size} bytes is over the {_MAX_MESSAGE} limit"
        raise ConnectionError(msg)
    return msgpack.unpackb(await reader.readexactly(size), raw=False)


# --- Worker side -----------------------------------------------------------------


class _Pipe:
    """The worker's one stream to the server, shared by every run drawing on it.

    Per process and loop, and counted: the first run in opens it, the last
    one out closes it. Replies are matched by request id, notifies by
    subscription id; both are read on the loop by one reader task.
    """

    _open: ClassVar[dict[tuple[str, asyncio.AbstractEventLoop], _Pipe]] = {}
    _opening: ClassVar[dict[tuple[str, asyncio.AbstractEventLoop], asyncio.Lock]] = {}

    def __init__(self, key: tuple[str, asyncio.AbstractEventLoop]) -> None:
        self._key = key
        self._held = 0
        self._ids = itertools.count(1)
        self._replies: dict[int, asyncio.Future[Any]] = {}
        self._subs: dict[int, PipeSubscription] = {}
        self._gone: set[str] = set()
        self._writer: asyncio.StreamWriter | None = None
        self._task: asyncio.Task[None] | None = None
        self._closed = False

    @classmethod
    async def acquire(cls, address: str) -> _Pipe:
        """The pipe to ``address`` for this loop, opened on first use."""
        key = (address, asyncio.get_running_loop())
        lock = cls._opening.setdefault(key, asyncio.Lock())
        async with lock:
            pipe = cls._open.get(key)
            if pipe is None or pipe._closed:
                pipe = cls(key)
                await pipe._connect(address)
                cls._open[key] = pipe
            pipe._held += 1
            return pipe

    async def release(self) -> None:
        """Let go of the pipe; the last holder closes it."""
        self._held -= 1
        if self._held > 0:
            return
        if _Pipe._open.get(self._key) is self:
            del _Pipe._open[self._key]
        await self._close()

    async def _connect(self, address: str) -> None:
        """Open the stream, or say plainly that no web answers: the run fails, the rest goes on."""
        host, port = _split(address)
        try:
            reader, self._writer = await asyncio.open_connection(host, port)
        except OSError as exc:
            msg = f"No web answers at {address}: is the space's web running? ({exc})"
            raise ConnectionError(msg) from exc
        self._task = asyncio.get_running_loop().create_task(self._read_loop(reader))

    async def _close(self) -> None:
        self._shut(ConnectionError("session pipe closed"))
        if self._task is not None:
            self._task.cancel()
            with suppress(asyncio.CancelledError, Exception):
                await self._task
        if self._writer is not None:
            self._writer.close()
            with suppress(Exception):
                await self._writer.wait_closed()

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
        writer.write(_pack(message))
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
        self.post([_SUB, sub.id, sub.sid, list(sub.path), sub.event])
        self._subs[sub.id] = sub

    def detach(self, sub: PipeSubscription) -> None:
        """Stop the server forwarding ``sub``'s notifies (idempotent)."""
        if self._subs.pop(sub.id, None) is None:
            return
        with suppress(ConnectionError):
            self.post([_UNSUB, sub.id])

    # ---- inbound ------------------------------------------------------------

    async def _read_loop(self, reader: asyncio.StreamReader) -> None:
        error: Exception = ConnectionError("session pipe closed by the server")
        try:
            while True:
                message = await _receive(reader)
                kind = message[0]
                if kind == _NOTIFY:
                    sub = self._subs.get(message[1])
                    if sub is not None:
                        sub._fire(message[2])
                elif kind == _GONE:
                    self._went(message[1])
                elif kind == _REPLY:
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
        self, pipe: _Pipe, sub_id: int, sid: str, path: tuple[str, ...], event: str | None
    ) -> None:
        self.id = sub_id
        self.sid = sid
        self.path = path
        self.event = event
        self._pipe = pipe
        self._callbacks: list[Callable[[object], None]] = []
        self._closed = False

    def bind(self, cb: Callable[[object], None]) -> None:
        """Register ``cb`` to fire on every notify for this path."""
        if self._closed or any(cb is bound for bound in self._callbacks):
            return
        if not self._callbacks:
            self._pipe.attach(self)
        self._callbacks.append(cb)

    def unbind(self, cb: Callable[[object], None]) -> None:
        """Drop a previously bound callback (idempotent)."""
        if not any(cb is bound for bound in self._callbacks):
            return
        self._callbacks = [bound for bound in self._callbacks if bound is not cb]
        if not self._callbacks:
            self._pipe.detach(self)

    def close(self) -> None:
        """Stop the server forwarding; further ``bind`` calls no-op."""
        if self._closed:
            return
        self._closed = True
        self._callbacks = []
        self._pipe.detach(self)

    def _fire(self, payload: object) -> None:
        dead: list[Callable[[object], None]] = []
        for cb in tuple(self._callbacks):
            try:
                cb(payload)
            except Exception:
                dead.append(cb)
        if dead:
            self._callbacks = [cb for cb in self._callbacks if not any(cb is gone for gone in dead)]
            if not self._callbacks:
                self._pipe.detach(self)


#: The way down to a place: each level's segment, type and props, as a frame's chain has it.
Place = tuple[tuple[str, str, dict[str, object]], ...]


class PipeSession(Session):
    """Window ``sid``, reached over the worker's pipe to the server.

    With a place, every path is taken from there. A frame that clears the whole
    tree, as ``ui.boot`` sends, clears what was drawn through this session and
    nothing else.
    """

    def __init__(self, pipe: _Pipe, sid: str, at: Place = ()) -> None:
        self._pipe = pipe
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
        self._pipe.live(self._sid)
        for placed in self._placed(frame):
            await self._pipe.apost([_SEND, self._sid, encode(placed)])
        # A drain with room in the buffer returns without suspending, so a run
        # drawing in a loop would hold the worker's loop until the buffer
        # fills. Yield once per frame: runs on one worker take turns.
        await asyncio.sleep(0)

    async def aread(self, path: tuple[str, ...], field: str | None = None) -> Any:  # noqa: ANN401 -- the browser's blob
        """Round trip read through the server to the browser, of ``field`` when named."""
        self._pipe.live(self._sid)
        return await self._pipe.request(_READ, self._sid, [*self._path, *path], field)

    def subscribe(self, path: tuple[str, ...], event: str | None = None) -> Subscription:
        """Observe notify frames for ``path``; ``event`` is the one the browser is asked for."""
        return self._pipe.subscribe(self._sid, (*self._path, *path), event)


class ConnectedSession(nu.Bracket):
    """Bind window ``sid`` as the session, over the pipe at ``address``.

    When the window has gone, before or while the body draws, that is no
    failure: it waits here to be cancelled, by whoever began this for the window.

    Args:
        address: ``host:port`` where :class:`~nuspace.web.pipe.SessionPipe` listens.
        sid: The id of the window's connection.
        at: The place in the tree of the window that all paths are taken from:
            a list of ``(segment, type, props)``, down to it. Empty for the whole tree.
        given: Whether to bind it at all. Asked on entry, so a rule can wrap any
            program, also one that yields a value, without a branch around it.

    Notes:
        - Async only: the pipe is a socket on the worker's loop.
    """

    def __init__(
        self,
        address: nu.StrArg,
        sid: nu.StrArg,
        at: nu.ListArg[object] | tuple[()] = (),
        given: nu.BoolArg = True,
        body: nu.Nu | None = None,
    ) -> None:
        super().__init__(body, address, sid, at, given)

    @contextmanager
    def _open(self, ctx: Context, *_: object) -> Iterator[Context]:
        msg = "A connected session is async only; use nu.arun"
        raise RuntimeError(msg)
        yield  # pragma: no cover - a generator, for the context manager

    @asynccontextmanager
    async def _aopen(
        self,
        ctx: Context,
        address: str,
        sid: str,
        at: Sequence[Sequence[Any]],
        given: bool,
    ) -> AsyncIterator[Context]:
        if not given:
            yield ctx
            return
        pipe = await _Pipe.acquire(address)
        place = tuple((segment, kind, props) for segment, kind, props in at)
        try:
            if await pipe.request(_OPEN, sid):
                try:
                    yield ctx.bind(Session, PipeSession(pipe, sid, place))
                    return
                except ConnectionError:
                    if await pipe.request(_OPEN, sid):
                        raise
            await asyncio.Event().wait()
        finally:
            await pipe.release()
