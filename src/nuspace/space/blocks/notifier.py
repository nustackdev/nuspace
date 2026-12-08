"""The notifier: the one Redis server a space's stores send their change notifications through.

Every process on a space reaches the same server at a unix socket derived
from its dir, so a write in one process wakes a watch in another. One
process owns it and the others publish to it. Which process that is, is
the assembly's call; local's is infra's, a process of its own, so the
server outlives a kernel that crashes.

- :func:`served`: the server started and owned for the body. It goes with
  its owner: nustd's keeper stops it when that process ends, however it ends.
- :func:`answering`: the owner's watch on its server. Its keeper starts a
  crashed server again; one that stops answering for good (a crash loop the
  keeper gave up on) raises :class:`NotifierGone`, so the space stops and
  says so rather than run on with no notifications.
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


__all__ = ["MISSES", "WATCH_EVERY", "Answers", "NotifierGone", "answering", "answers", "served"]


#: How long one ping waits for an answer.
PING = 0.5

#: Seconds between the owner's looks at its server.
WATCH_EVERY = 2.0

#: Looks in a row the server may miss before it counts as gone. Its keeper starts
#: a crashed one again within about two seconds: missing this many, it gave up.
MISSES = 3


class NotifierGone(RuntimeError):  # noqa: N818 -- a state: the server is gone
    """The space's notification server stopped answering and its keeper did not start it again."""


def answers(path: str | os.PathLike[str]) -> bool:
    """Whether the server of the dir ``path`` answers a ping now."""
    return ping(socket_path_at(Path(path)), PING)


#: ``Answers(path)``: :func:`answers` as a query, asked when the term runs. A ping over
#: the server's socket, which nu has no op for: ``path`` may be a query too.
Answers = nu.host(answers)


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
    """Never returns while the bound server answers; raises once it missed :data:`MISSES` looks in a row.

    The owner's watch, raced against its body. A look is a ping, every
    :data:`WATCH_EVERY` seconds. Needs the server bound (:func:`served`).

    Args:
        log: Where the server's log is, named in the error.

    Raises:
        NotifierGone: (when it runs) the server is gone for good.
    """
    said = nu.Str("the notification server stopped answering and was not started again, see ")
    look = nu.IfDo(nu.Not(nustd.redis.server.Ping()), nu.raise_(NotifierGone, said + nu.Str(log)))
    missed = nu.Retry(look, max_attempts=MISSES, delay=WATCH_EVERY, errors=NotifierGone)
    return nu.ForeverDo(nu.DelayedDo(WATCH_EVERY, missed))
