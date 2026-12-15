"""Nu interactions nuspace needs and nu does not have yet. Generic: nothing here knows a plane.

- :class:`MintId`: a fresh time ordered id, minted each time it evaluates.
- :data:`FreeAddress`: ``host:port`` with a port nothing listens on, picked each time it evaluates.
"""

from __future__ import annotations

import itertools
import socket
import time
import uuid
from typing import TYPE_CHECKING

import nu
from nu.lang import ScalarQuery, is_null


if TYPE_CHECKING:
    from collections.abc import Callable

    from nu.lang.runtime import Runtime


__all__ = [
    "FreeAddress",
    "MintId",
    "free_address",
    "mint_ordered_id",
]


_ORDER_COUNTER = itertools.count()


def mint_ordered_id(prefix: str) -> str:
    """A time ordered id like ``p_<12 hex ms>_<4 hex seq>_<4 hex rand>``.

    A container lists sorted by key, so ids that sort by the moment they were
    minted give creation order with nothing storing it.

    Args:
        prefix: What the id starts with, eg ``p`` for a plane.
    """
    stamp = format(int(time.time() * 1000), "012x")
    # The counter separates two ids in one millisecond, the random tail two
    # processes, where the counter restarts from zero.
    seq = format(next(_ORDER_COUNTER) % 0x10000, "04x")
    return f"{prefix}_{stamp}_{seq}_{uuid.uuid4().hex[:4]}"


class MintId(ScalarQuery):
    """A fresh :func:`mint_ordered_id`, minted each time it is evaluated.

    Args:
        prefix: The id's prefix.

    Yields:
        The id, a str.

    Raises:
        ValueError: The prefix reads NULL.
    """

    def _compile(self, nid: int, children: tuple[Callable, ...]) -> Callable:
        (prefix,) = children

        def thunk(rt: Runtime) -> object:
            return _minted(prefix(rt))

        return thunk

    def _acompile(self, nid: int, children: tuple[Callable, ...]) -> Callable:
        (prefix,) = children

        async def athunk(rt: Runtime) -> object:
            return _minted(await prefix(rt))

        return athunk


def _minted(prefix: object) -> str:
    """A fresh id under ``prefix``, refused when the prefix read NULL."""
    if is_null(prefix):
        msg = "MintId: the prefix read NULL"
        raise ValueError(msg)
    return mint_ordered_id(str(prefix))


def free_address(host: str = "127.0.0.1") -> str:
    """``host:port`` with a port nothing listens on now."""
    with socket.socket() as s:
        s.bind((host, 0))
        return f"{host}:{s.getsockname()[1]}"


#: ``FreeAddress(host="127.0.0.1")``: :func:`free_address` as a term, picked each time it runs.
FreeAddress = nu.host(free_address, name="FreeAddress")
