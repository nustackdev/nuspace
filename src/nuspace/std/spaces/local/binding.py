"""The two stores of a space, and the Redis that tells its processes of each other's changes."""

from __future__ import annotations

import nu
import nustd.fs as fs
import nustd.kv as kv
import nustd.redis.server as redis
from nucell.store import Store
from nucell_std.state import State

from .layout import REDIS, SPACE, STATE, STORE


__all__ = ["mounted", "served", "stores", "stores_at"]


def mounted(root: nu.StrArg, *, create: nu.BoolArg = False) -> nu.Bind:
    """The mount all else here reads its paths from. Links in a space are followed wherever they go."""
    return fs.mount(root, tag=SPACE, create=create, follow="any")


def served() -> nu.Bind:
    """The Redis of the space, for who runs it. It has to be there before the stores open."""
    return redis.server(REDIS.where())


def stores() -> nu.With:
    """Both stores."""
    url = redis.url_for(REDIS.where())
    return nu.With(
        kv.sqlite_navigator_redis(
            STORE.where(), tags=(Store,), redis_url=url, channel_prefix="nuspace.store"
        ),
        kv.sqlite_navigator_redis(
            STATE.where(), tags=(State,), redis_url=url, channel_prefix="nuspace.state"
        ),
    )


def stores_at(root: str) -> nu.With:
    """Both stores, for a process that has no mount yet, such as a worker."""
    return nu.With(mounted(root), stores())
