"""``SessionPipe``: every window of the server on one socket, for other processes to draw on."""

from __future__ import annotations

import asyncio
import logging
from contextlib import suppress
from typing import TYPE_CHECKING, Any

import nu
from nustd.ui.core import decode

from .wire import (
    GONE,
    MAX_MESSAGE,
    NOTIFY,
    OPEN,
    READ,
    REPLY,
    SEND,
    SUB,
    UNSUB,
    pack,
    receive,
    split,
)


if TYPE_CHECKING:
    from collections.abc import Callable

    from nu.lang.runtime import Context
    from nustd.ui.core import Session, Subscription
    from nustd.ws_server import WebServer


__all__ = ["SessionPipe"]

_log = logging.getLogger(__name__)


class _Worker:
    """One worker's stream, as the server sees it: its subscriptions by id."""

    def __init__(self, writer: asyncio.StreamWriter) -> None:
        self.writer = writer
        self.subs: dict[int, tuple[Subscription, Callable[[object], None]]] = {}

    def post(self, message: list[Any]) -> None:
        """Queue one message to the worker. Never waits, never blocks the loop.

        A worker that leaves :data:`~.wire.MAX_MESSAGE`
        unread is stuck for every window it serves: its stream is cut, so its
        runs fail rather than the server's memory grow.

        Raises:
            ConnectionError: The stream is closed, or was just cut.
        """
        if self.writer.is_closing():
            msg = "worker pipe closed"
            raise ConnectionError(msg)
        if self.writer.transport.get_write_buffer_size() > MAX_MESSAGE:
            self.writer.close()
            msg = "worker pipe cut: it stopped reading"
            raise ConnectionError(msg)
        self.writer.write(pack(message))

    def gone(self, sid: str) -> None:
        """Tell the worker connection ``sid`` is gone."""
        with suppress(ConnectionError):
            self.post([GONE, sid])

    def unsubscribe(self, sub_id: int) -> None:
        """Release one forwarded subscription: the server session hears the unbind and the close."""
        entry = self.subs.pop(sub_id, None)
        if entry is not None:
            sub, cb = entry
            sub.unbind(cb)
            sub.close()

    def drop(self) -> None:
        for sub_id in tuple(self.subs):
            self.unsubscribe(sub_id)


class SessionPipe(nu.Fabric):
    """The server's end: routes the messages of every worker to the book of the web server.

    Runs on the loop the browser sockets live on and only ever reads and
    writes messages there, so a worker can never hold that loop up. Async
    only: it listens on that loop.

    Args:
        address: ``host:port`` to listen on. With port 0 it takes a free one,
            and ``address`` says which once it listens.
    """

    async_only = True

    def __init__(self, address: str) -> None:
        self.address = address
        self._web: WebServer | None = None
        self._uploads: str | None = None
        self._server: asyncio.Server | None = None
        self._workers: set[asyncio.Task[None]] = set()

    async def asetup(self, ctx: Context) -> None:
        """Take the server's book, and where its uploads are, and start listening."""
        # Here, not at the top, as a worker imports this module too. Where this
        # runs the server is loaded already.
        from nustd.ui.hosting.uploads import UploadArea
        from nustd.ws_server import WebServer

        self._web = ctx.get(WebServer)
        self._uploads = str(ctx.get(UploadArea).root) if ctx.has(UploadArea) else None
        host, port = split(self.address)
        self._server = await asyncio.start_server(self._serve, host, port)
        self.address = "{}:{}".format(*self._server.sockets[0].getsockname()[:2])

    async def acleanup(self) -> None:
        """Stop listening and drop every worker's stream."""
        if self._server is not None:
            self._server.close()
            self._server = None
        for task in tuple(self._workers):
            task.cancel()
        for task in tuple(self._workers):
            with suppress(asyncio.CancelledError, Exception):
                await task

    def _session(self, sid: str) -> Session | None:
        return None if self._web is None else self._web.session(sid)

    async def _serve(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        task = asyncio.current_task()
        if task is not None:
            self._workers.add(task)
        worker = _Worker(writer)
        try:
            while True:
                await self._handle(worker, await receive(reader))
        except (asyncio.IncompleteReadError, ConnectionError, OSError):
            pass  # the worker went away
        finally:
            if task is not None:
                self._workers.discard(task)
            worker.drop()
            writer.close()

    async def _handle(self, worker: _Worker, message: list[Any]) -> None:
        kind = message[0]
        if kind == SEND:
            # Awaited in line: frames from one worker reach the socket in the
            # order they were sent, and a slow window slows only its writers.
            sid = message[1]
            session = self._session(sid)
            if session is None:
                worker.gone(sid)
                return
            try:
                frame = decode(message[2])
            except Exception:  # one bad frame: dropped, the window stays
                _log.exception("session pipe: a frame for %s could not be read", sid)
                return
            try:
                await session.send(frame)
            except Exception:
                # Gone only when the window is: one closed mid write has left the
                # book. Any other failure drops this frame and keeps the window, as
                # the worker never hears one back once told it is gone.
                if self._session(sid) is not session:
                    worker.gone(sid)
                else:
                    _log.exception("session pipe: a frame for %s could not be sent", sid)
        elif kind == SUB:
            self._subscribe(worker, message[1], message[2], tuple(message[3]), message[4])
        elif kind == UNSUB:
            worker.unsubscribe(message[1])
        elif kind == READ:
            # Its own task: a read waits on the browser, and the stream does
            # not stop for it.
            asyncio.get_running_loop().create_task(
                self._read(worker, message[1], message[2], tuple(message[3]), message[4])
            )
        elif kind == OPEN:
            there = self._session(message[2]) is not None
            with suppress(ConnectionError):
                worker.post(
                    [REPLY, message[1], True, {"uploads": self._uploads} if there else None]
                )

    def _subscribe(
        self, worker: _Worker, sub_id: int, sid: str, path: tuple[str, ...], event: str | None
    ) -> None:
        worker.unsubscribe(sub_id)  # a rebind after the last unbind reuses the id
        session = self._session(sid)
        if session is None:
            worker.gone(sid)  # nothing will ever notify: the worker is told
            return
        sub = session.subscribe(path, event)

        def forward(payload: object) -> None:
            worker.post([NOTIFY, sub_id, payload])

        sub.bind(forward)
        worker.subs[sub_id] = (sub, forward)

    async def _read(
        self, worker: _Worker, rid: int, sid: str, path: tuple[str, ...], field: str | None
    ) -> None:
        session = self._session(sid)
        if session is None:
            reply = [REPLY, rid, False, f"No live connection for {sid!r}"]
        else:
            try:
                reply = [REPLY, rid, True, await session.aread(path, field)]
            except Exception as exc:
                reply = [REPLY, rid, False, f"{type(exc).__name__}: {exc}"]
        with suppress(ConnectionError):
            worker.post(reply)
