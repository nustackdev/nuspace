"""Windows of a server, for other processes to draw on.

A program that draws may run in another process than the server that holds the
window. The two talk over a pipe: one TCP stream for each :class:`Connection`,
with the messages of all the windows it draws on.

- :mod:`.fabric`: ``SessionPipe``, the end beside the server.
- :mod:`.refs`: ``SessionPipeRef``, which that end is asked through.
- :mod:`.connection`: ``Connection``, the other end, and the ``PipeSession`` that draws over it.
- :mod:`.brackets`: ``served_sessions`` and ``ConnectedSession``, which bind the two ends.
- :mod:`.wire`: the messages between them.

::

    # beside the server, inside its bracket
    served_sessions("127.0.0.1:0", body=...)
    SessionPipeRef().address()

    # in any process that is told the address and the id of the window
    ConnectedSession(address, sid, body=ui.TextRef("said").set("hi"))

**Why a pipe and not a proxy.** Both ends are asyncio loops, and the server's
is the one every browser socket lives on. A proxy is a blocking call: a
browser edit firing into the worker would block the server's loop while the
worker, drawing in answer, needs that same loop. Here nothing blocks and
nothing calls back: the server only reads and writes messages, the worker owns
its subscriptions, and a notify is one message.

This package loads no web server, so a worker can import it cheaply.
"""

from .brackets import ConnectedSession, served_sessions
from .connection import Connection, PipeSession
from .fabric import SessionPipe
from .refs import SessionPipeRef


__all__ = [
    "ConnectedSession",
    "Connection",
    "PipeSession",
    "SessionPipe",
    "SessionPipeRef",
    "served_sessions",
]
