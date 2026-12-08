"""How local tells the ``.web`` selector where web's tab sessions answer: a key web sets in infra's redis.

Web picks a free port when it starts and sets ``host:port`` under
:data:`ADDRESS_KEY` in the space's notification server (infra's redis, up
whenever the kernel or web runs) through :data:`ADDRESS`, and deletes it
when it stops, however it stops. While it runs it sets the key again
whenever it finds it gone, every :data:`KEEP_EVERY` seconds: a notification
server started again after a crash comes back empty, and the next load finds
the address all the same. The ``.web`` entry local hands the
kernel reads that key, as a term, when a tab's cell opens its session. So no process holds a port of a web
process: a web restarted on another port is found by the next load. No
key (no web started, or it stopped) fails that cell, and so does an
address nobody answers at (a web killed before it could delete it); the
kernel goes on.
"""

from __future__ import annotations

import socket
from typing import TYPE_CHECKING

import nu
from nuspace.web.tab.selectors import selectors as _web_selectors
from nustd.redis import client


if TYPE_CHECKING:
    from nuspace.selector import Entry


__all__ = [
    "ADDRESS",
    "ADDRESS_KEY",
    "KEEP_EVERY",
    "NO_WEB",
    "FreeAddress",
    "address",
    "forgotten",
    "free_address",
    "kept",
    "recorded",
    "web_selectors",
]


#: The key web keeps its session address under, in the space's redis.
ADDRESS_KEY = ("web", "session_addr")

#: The client web's address is set, read and deleted through, bound to the space's redis.
ADDRESS = client.RedisRef("nuspace.web.addr")

#: Seconds between web's looks at its key while it runs, set again when gone.
KEEP_EVERY = 1.0

#: What a tab's cell raises when no web says where its tabs answer.
NO_WEB = "No web runs on this space: nothing says where its tabs answer"


def address(key: tuple[str, ...] = ADDRESS_KEY) -> nu.Nu:
    """Web's session address under ``key``, read from the space's redis when it runs. Needs :data:`ADDRESS` bound.

    Raises:
        ConnectionError: (when it runs) no key, or no server to read it from:
            no web runs on this space.
    """
    import redis.exceptions  # at build of the entry: carriers that load it have redis

    read = nu.Require(ADDRESS.exists(key), ADDRESS.get(key), NO_WEB, exc_cls=ConnectionError)
    gone = nu.raise_(ConnectionError, NO_WEB)
    return nu.TryCatch(read, errors=redis.exceptions.ConnectionError, catch=gone)


def free_address(host: str = "127.0.0.1") -> str:
    """``host:port`` with a port nothing listens on now."""
    with socket.socket() as s:
        s.bind((host, 0))
        return f"{host}:{s.getsockname()[1]}"


#: ``FreeAddress(host="127.0.0.1")``: :func:`free_address` as a term, picked each time it runs.
FreeAddress = nu.host(free_address, name="FreeAddress")


def recorded(address: nu.StrArg, body: nu.Nu) -> nu.Nu:
    """``body`` with ``address`` set under :data:`ADDRESS_KEY` while it runs, deleted after, however it ends.

    Kept set while ``body`` runs (:func:`kept`). Needs :data:`ADDRESS` bound
    to the space's redis.
    """
    held = ADDRESS.set(ADDRESS_KEY, address) >> nu.Race(body, kept(address))
    return nu.TryCatch(held, finally_=forgotten())


def kept(address: nu.StrArg) -> nu.Nu:
    """:data:`ADDRESS_KEY` set again whenever it is found gone, every :data:`KEEP_EVERY` seconds. Never returns.

    The server went and came back empty (its keeper restarts a crashed one).
    A look while no server answers is skipped: the next one sets it.
    """
    import redis.exceptions  # at build of web's term only

    # Any failure of one look (no server, a timeout, a server mid start) is skipped: web never ends on it.
    lost = (redis.exceptions.RedisError, OSError)
    again = nu.IfDo(nu.Not(ADDRESS.exists(ADDRESS_KEY)), ADDRESS.set(ADDRESS_KEY, address))
    look = nu.TryCatch(again, errors=lost, catch=nu.Noop())
    return nu.ForeverDo(nu.DelayedDo(KEEP_EVERY, look))


def forgotten() -> nu.Nu:
    """:data:`ADDRESS_KEY` deleted. A server gone already (infra stopped before web) held nothing to delete."""
    import redis.exceptions  # at build of web's term only

    lost = (redis.exceptions.ConnectionError, OSError)
    return nu.TryCatch(ADDRESS.delete(ADDRESS_KEY), errors=lost, catch=nu.Noop())


def web_selectors(url: str, uploads: str) -> dict[str, Entry]:
    """Web's selector map as local hands it to the kernel: the address read from the space's redis as a term.

    Both are asked where the kernel opens: the redis url of local's
    notification server (``binding.redis_url()``) and the upload area's
    dir on local's mount of the data dir (:data:`~.layout.UPLOADS_DIR`), the
    same web is handed. Carriers run on this machine, so both hold in every
    process a prog loads in.

    Args:
        url: The space's redis url, where web keeps its address.
        uploads: The upload area's dir, absolute.
    """
    return _web_selectors(address(), uploads=uploads, around=client.connect(ADDRESS, url))
