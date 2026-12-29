"""``served_sessions`` and ``ConnectedSession``: the two ends of the pipe, each bound for a body."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager, contextmanager
from typing import TYPE_CHECKING, Any

import nu
from nu.lang import UNSET, Unset
from nustd.ui.core import Session
from nustd.ui.uploads import UploadView

from .connection import Connection, PipeSession
from .fabric import SessionPipe


if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Iterator, Sequence

    from nu.lang.runtime import Context


__all__ = ["ConnectedSession", "served_sessions"]


def served_sessions(address: nu.StrArg, *, body: nu.Nu | Unset = UNSET) -> nu.Bind:
    """Every window of the server on one socket, for other processes to draw on.

    Goes inside the bracket of the server, and inside that of its uploads when
    it takes any: then those programs can read them too. Where it listens is
    ``SessionPipeRef().address()``.

    Args:
        address: ``host:port`` to listen on. Port 0 takes a free one.
        body: What runs with it. Left out inside ``nu.With``.
    """
    return nu.Bind(SessionPipe, kwargs={"address": address}, body=body)


@asynccontextmanager
async def _connected(ctx: Context, address: str) -> AsyncIterator[Context]:
    """``ctx`` with a :class:`Connection` to ``address``: the one that is bound, else one of its own."""
    if ctx.has(Connection, address) and ctx.get(Connection, address).is_open:
        yield ctx
        return
    connection = Connection(address)
    await connection.asetup(ctx)
    try:
        yield ctx.bind(Connection, connection, address)
    finally:
        await connection.acleanup()


class ConnectedSession(nu.Bracket):
    """Bind window ``sid`` as the session, over the pipe at ``address``, and what it uploads.

    The :class:`Connection` it opens is bound for the body, and a
    ``ConnectedSession`` in there draws through the same one. In another process
    that one is out of reach, so there it opens its own.

    When the window has gone, before or while the body draws, that is no
    failure: it waits here to be cancelled, by whoever began this for the window.

    Args:
        address: ``host:port`` where the :class:`SessionPipe` listens.
        sid: The id of the window's connection.
        at: The place in the tree of the window that all paths are taken from:
            a list of ``(segment, type, props)``, down to it. Empty for the whole tree.
        given: Whether to bind it at all. Asked on entry, so a rule can wrap any
            program, also one that yields a value, without a branch around it.
        body: What draws. Left out inside ``nu.With``.

    Notes:
        - Async only: the pipe is a socket on the loop it runs on.
    """

    def __init__(
        self,
        address: nu.StrArg,
        sid: nu.StrArg,
        at: nu.ListArg[object] | tuple[()] = (),
        given: nu.BoolArg = True,
        body: nu.Nu | Unset = UNSET,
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
        place = tuple((segment, kind, props) for segment, kind, props in at)
        async with _connected(ctx, address) as inner:
            connection = inner.get(Connection, address)
            window = await connection.window(sid)
            if window is not None:
                bound = inner.bind(Session, PipeSession(connection, sid, place))
                if window["uploads"] is not None:
                    bound = bound.bind(UploadView, UploadView(window["uploads"], sid))
                try:
                    yield bound
                    return
                except ConnectionError:
                    if await connection.window(sid) is not None:
                        raise
            await asyncio.Event().wait()
