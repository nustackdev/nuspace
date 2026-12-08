"""How local tells the ``.web`` selector where web's tab sessions answer: a key web sets in infra's redis, the entry reads.

A selector entry runs as a plain call where a prog loads, so it cannot read a store,
nor run a term: :class:`RedisAddress` reads the key with a plain redis
client. Web picks a free port when it starts and sets ``host:port`` under
:data:`ADDRESS_KEY` in the space's notification server (infra's redis, up
whenever the kernel or web runs) through :data:`ADDRESS`, and deletes it
when it stops, however it stops. The ``.web`` entry local hands the
kernel reads that key at every load. So no process holds a port of a web
process: a web restarted on another port is found by the next load. No
key (no web started, or it stopped) fails that cell, and so does an
address nobody answers at (a web killed before it could delete it); the
kernel goes on.
"""

from __future__ import annotations

import socket
from typing import TYPE_CHECKING

import nu
from nuspace.web.selectors import selectors as _web_selectors
from nustd.redis import client


if TYPE_CHECKING:
    from nuspace.selector import Entry


__all__ = [
    "ADDRESS",
    "ADDRESS_KEY",
    "FreeAddress",
    "RedisAddress",
    "forgotten",
    "free_address",
    "recorded",
    "web_selectors",
]


#: The key web keeps its session address under, in the space's redis.
ADDRESS_KEY = ("web", "session_addr")

#: The client web sets and deletes :data:`ADDRESS_KEY` through, bound to the space's redis.
ADDRESS = client.RedisRef("nuspace.web.addr")


def free_address(host: str = "127.0.0.1") -> str:
    """``host:port`` with a port nothing listens on now."""
    with socket.socket() as s:
        s.bind((host, 0))
        return f"{host}:{s.getsockname()[1]}"


#: ``FreeAddress(host="127.0.0.1")``: :func:`free_address` as a term, picked each time it runs.
FreeAddress = nu.host(free_address, name="FreeAddress")


def recorded(address: nu.StrArg, body: nu.Nu) -> nu.Nu:
    """``body`` with ``address`` set under :data:`ADDRESS_KEY` while it runs, deleted after, however it ends.

    Needs :data:`ADDRESS` bound to the space's redis.
    """
    return nu.TryCatch(ADDRESS.set(ADDRESS_KEY, address) >> body, finally_=forgotten())


def forgotten() -> nu.Nu:
    """:data:`ADDRESS_KEY` deleted. A server gone already (infra stopped before web) held nothing to delete."""
    import redis.exceptions  # at build of web's term only

    lost = (redis.exceptions.ConnectionError, OSError)
    return nu.TryCatch(ADDRESS.delete(ADDRESS_KEY), errors=lost, catch=nu.Noop())


class RedisAddress:
    """``() -> "host:port"``: the session address web recorded, read from the space's redis at every call.

    A class, so the factory holding it is plain data. It reads with a plain
    redis client and decodes with ``nustd.redis.client.codec``: exactly what
    web wrote through :data:`ADDRESS`.

    Args:
        url: The space's redis url (``unix://...``).
        key: The key web keeps its address under: :data:`ADDRESS_KEY`.

    Raises:
        ConnectionError: (when called) No key, or no server answering: no
            web runs on this space.
    """

    __slots__ = ("key", "url")

    def __init__(self, url: str, key: tuple[str, ...] = ADDRESS_KEY) -> None:
        self.url = url
        self.key = key

    def __call__(self) -> str:
        """The address under the key, read now."""
        import redis  # at use: carriers that never load a .web cell never import it

        try:
            with redis.Redis.from_url(self.url) as r:
                raw = r.get(client.codec.encode_key(self.key))
        except redis.exceptions.ConnectionError:
            raw = None
        address = "" if raw is None else client.codec.decode_value(raw)
        if not address:
            msg = "No web runs on this space: nothing says where its tabs answer"
            raise ConnectionError(msg)
        return address


def web_selectors(url: str, uploads: str) -> dict[str, Entry]:
    """Web's selector map as local hands it to the kernel: the address read from the space's redis at every load.

    Both are asked where the kernel opens: the redis url of local's
    notification server (``binding.redis_url()``) and the upload area's
    dir on local's mount of the data dir (:data:`~.layout.UPLOADS_DIR`), the
    same web is handed. Carriers run on this machine, so both hold in every
    process a prog loads in.

    Args:
        url: The space's redis url, where web keeps its address.
        uploads: The upload area's dir, absolute.
    """
    return _web_selectors(RedisAddress(url, ADDRESS_KEY), uploads=uploads)
