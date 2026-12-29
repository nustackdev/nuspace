"""The stores of a space, and the Redis that tells its processes of each other's changes."""

from __future__ import annotations

import nu
import nustd.blob as blob
import nustd.fs as fs
import nustd.kv as kv
import nustd.redis.server as redis
from nucell.store import Store
from nucell_std.blob import Blobs
from nucell_std.state import State
from nustd.redis.server.resources import ping

from .layout import BLOBS, REDIS, SPACE, STATE, STORE


__all__ = ["answers", "mounted", "quiet_stores", "served", "stores", "stores_at"]


def mounted(root: nu.StrArg, *, create: nu.BoolArg = False) -> nu.Bind:
    """The mount all else here reads its paths from. Links in a space are followed wherever they go."""
    return fs.mount(root, tag=SPACE, create=create, follow="any")


def served() -> nu.Bind:
    """The Redis of the space, for who runs it. It has to be there before the stores open."""
    return redis.server(REDIS.where())


_Answers = nu.host(ping, name="Answers")


def answers() -> nu.Bool:
    """Whether the Redis of the space is there now, so whether somebody runs the space."""
    return nu.Bool(_Answers(redis.socket_path_for(REDIS.where())))


def quiet_stores() -> nu.With:
    """All stores, telling no other process of changes."""
    return nu.With(
        kv.sqlite_navigator(STORE.where(), tags=(Store,)),
        kv.sqlite_navigator(STATE.where(), tags=(State,)),
        blob.files(Blobs, BLOBS.where()),
    )


def stores() -> nu.With:
    """All stores, telling all processes of the space of changes. A blob is only found by its id, so none is told of."""
    url = redis.url_for(REDIS.where())
    return nu.With(
        kv.sqlite_navigator_redis(
            STORE.where(), tags=(Store,), redis_url=url, channel_prefix="nuspace.store"
        ),
        kv.sqlite_navigator_redis(
            STATE.where(), tags=(State,), redis_url=url, channel_prefix="nuspace.state"
        ),
        blob.files(Blobs, BLOBS.where()),
    )


def stores_at(root: str) -> nu.With:
    """All stores, for a process that has no mount yet, such as a worker."""
    return nu.With(mounted(root), stores())
