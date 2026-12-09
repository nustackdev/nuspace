"""The notifier: the one Redis server a space's stores send their change notifications through.

Every process on a space reaches the same server at a unix socket derived
from its dir, so a write in one process wakes a watch in another. One
process owns it and the others publish to it. Which process that is, is
the assembly's call; local's is infra's, a process of its own, so the
server outlives a kernel that crashes.

- :func:`served`: the server started and owned for the body. It goes with
  its owner: nustd's keeper stops it when that process ends, however it ends.
- :func:`answering`: the owner's watch on its server. Its keeper starts a
  crashed server again; one its keeper no longer runs (a crash loop it gave
  up on) raises :class:`NotifierGone`, so the space stops and says so rather
  than run on with no notifications. A server slow to answer is not gone.
- :func:`answers`, :data:`Answers`: whether the server answers now, plain
  and as a query. A process that may run without one (``open``) branches
  on it with ``nu.IfDo``: with no server up nobody listens, so it binds
  stores that publish nothing. An entry point that needs the server checks it through
  :func:`~.required.required`.

The socket lives in ``/tmp`` of the machine, so a server serves one machine.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import nu
import nustd.redis.server
from nustd.redis.server.resources import ping, socket_path_at


if TYPE_CHECKING:
    import os

    from nustd.pathlib import PathLikeArg
    from nustd.redis.server import RedisServer


__all__ = ["MISSES", "WATCH_EVERY", "Answers", "NotifierGone", "answering", "answers", "served"]


#: How long one ping waits for an answer.
PING = 0.5

#: Seconds between the owner's looks at its server.
WATCH_EVERY = 2.0

#: Looks in a row the server may be down before it counts as gone. Its keeper starts
#: a crashed one again within about two seconds: down this many, it gave up.
MISSES = 3


class NotifierGone(RuntimeError):  # noqa: N818 -- a state: the server is gone
    """The space's notification server stopped answering and its keeper did not start it again."""


def answers(path: str | os.PathLike[str]) -> bool:
    """Whether the server of the dir ``path`` answers a ping now."""
    return ping(socket_path_at(Path(path)), PING)


#: ``Answers(path)``: :func:`answers` as a query, asked when the term runs. A ping over
#: the server's socket, which nu has no op for: ``path`` may be a query too.
Answers = nu.host(answers)


@nu.host
def _Kept(server: RedisServer) -> bool:  # noqa: N802
    """``_Kept(server)``: whether its keeper runs the server now. Host: a look at the keeper's process.

    False once the keeper exited, and for a moment between a crash and its restart.
    """
    return server.pid is not None


def served(path: PathLikeArg) -> nu.Provide:
    """The server of the dir ``path`` started for the body and stopped at its end. The owner's.

    Put before the navigators in a ``nu.With``: the server answers before
    their publishers connect, and stops after they close. Its url is
    ``nustd.redis.server.url_for(path)``, which every other process and every
    worker build on their own.

    Args:
        path: The server's dir, absolute, or a query yielding it: read when
            the bracket opens.
    """
    return nustd.redis.server.server(path)


def answering(log: nu.StrArg) -> nu.Nu:
    """Never returns while the bound server is kept up; raises once it was down :data:`MISSES` looks in a row.

    The owner's watch, raced against its body. A look, every
    :data:`WATCH_EVERY` seconds, asks whether the keeper still runs the
    server, and pings only when it does not: a server alive and slow to
    answer (paused, loaded) is never taken for gone, and one still
    answering is not either. Needs the server bound (:func:`served`).

    Args:
        log: Where the server's log is, named in the error.

    Raises:
        NotifierGone: (when it runs) the server is gone for good.
    """
    said = nu.Str("the notification server stopped answering and was not started again, see ")
    up = nu.Or(_Kept(nustd.redis.server.ServerRef()), nustd.redis.server.Ping())
    look = nu.IfDo(nu.Not(up), nu.raise_(NotifierGone, said + nu.Str(log)))
    missed = nu.Retry(look, max_attempts=MISSES, delay=WATCH_EVERY, errors=NotifierGone)
    return nu.ForeverDo(nu.DelayedDo(WATCH_EVERY, missed))
