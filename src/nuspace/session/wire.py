"""The messages between the two ends of the pipe, and how they lie on the stream.

Each is a msgpack array with its length in front. The first item is the kind:

- worker -> server: ``open(rid, sid)``, ``send(sid, frame)``,
  ``read(rid, sid, path, field)``, ``sub(id, sid, path, event)``, ``unsub(id)``
- server -> worker: ``reply(rid, ok, value)``, ``notify(id, payload)``,
  ``gone(sid)``

``open`` asks for the connection ``sid``. The value is nil when the server has
none, else ``{uploads}``: the directory where the server puts the files that its
windows upload, or nil when it takes none. Both ends are on one machine, so the
worker reads them there.

``gone`` says the server has no connection ``sid`` any more: answered to a
``send`` or a ``sub`` that names it. The worker closes its subscriptions on
that sid, and every later ``send``, ``read`` or ``sub`` on it raises
``ConnectionError``, so a run drawing on a window that went fails at its next
draw instead of drawing into nothing.

``frame`` is a frame already encoded the way the browser reads it. ``field``
and ``event`` are a string or nil, as the session ABC takes them.

**Watches.** The browser only sends the events someone listens to, and the
server's own session counts the listeners. The pipe adds no counting: a
subscription goes over as ``sub`` when its first callback binds and as
``unsub`` when its last one unbinds or it closes, and the server binds and
closes a real one for it.
"""

from __future__ import annotations

import struct
from typing import TYPE_CHECKING, Any

import msgpack


if TYPE_CHECKING:
    import asyncio


__all__ = [
    "GONE",
    "MAX_MESSAGE",
    "NOTIFY",
    "OPEN",
    "READ",
    "REPLY",
    "SEND",
    "SUB",
    "UNSUB",
    "pack",
    "receive",
    "split",
]


OPEN = "open"
SEND = "send"
READ = "read"
SUB = "sub"
UNSUB = "unsub"
REPLY = "reply"
NOTIFY = "notify"
GONE = "gone"

#: The most bytes of one message, and of what the server keeps for a worker that doesn't read.
MAX_MESSAGE = 16 * 1024 * 1024

_HEADER = struct.Struct("!I")


def split(address: str) -> tuple[str, int]:
    """The host and the port of ``host:port``. No host is this machine."""
    host, _, port = address.rpartition(":")
    return host or "127.0.0.1", int(port)


def pack(message: list[Any]) -> bytes:
    """One message, as it goes on the stream."""
    body = msgpack.packb(message, use_bin_type=True)
    return _HEADER.pack(len(body)) + body


async def receive(reader: asyncio.StreamReader) -> list[Any]:
    """The next message.

    Raises:
        IncompleteReadError: The stream ended.
        ConnectionError: The message is over :data:`MAX_MESSAGE`.
    """
    (size,) = _HEADER.unpack(await reader.readexactly(_HEADER.size))
    if size > MAX_MESSAGE:
        msg = f"pipe message of {size} bytes is over the {MAX_MESSAGE} limit"
        raise ConnectionError(msg)
    return msgpack.unpackb(await reader.readexactly(size), raw=False)
