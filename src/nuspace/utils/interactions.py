"""Nu interactions nuspace needs and nu does not have yet. Generic: nothing here knows a plane.

- :class:`MintId`: a fresh time ordered id, minted each time it evaluates.
- :class:`InKeyChars`: whether a key is spelled in key chars.

Each is hand written rather than ``nu.host``, so a term holding it pickles.
"""

from __future__ import annotations

import itertools
import re
import time
import uuid
from typing import TYPE_CHECKING

from nu.lang import ScalarQuery, is_null


if TYPE_CHECKING:
    from collections.abc import Callable

    from nu.lang.runtime import Runtime


__all__ = [
    "KEY_CHARS",
    "NAME_CHARS",
    "InKeyChars",
    "InNameChars",
    "MintId",
    "in_key_chars",
    "in_name_chars",
    "mint_ordered_id",
]


_ORDER_COUNTER = itertools.count()

#: A key's spelling, the key chars: letters of either case, digits, ``_`` and ``-``,
#: one at least. No ``/``. Keys are case-sensitive: ``Notes`` and ``notes`` are two keys.
KEY_CHARS = re.compile(r"[A-Za-z0-9_-]+")


#: A name's spelling, slug-safe: :data:`KEY_CHARS` and ``.``. ``.`` and ``..`` are refused apart.
NAME_CHARS = re.compile(r"[A-Za-z0-9_.-]+")


def in_name_chars(name: object) -> bool:
    """Whether ``name`` is a str spelled in name chars (:data:`NAME_CHARS`)."""
    return isinstance(name, str) and NAME_CHARS.fullmatch(name) is not None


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


def in_key_chars(key: object) -> bool:
    """Whether ``key`` is a str spelled in key chars (:data:`KEY_CHARS`)."""
    return isinstance(key, str) and KEY_CHARS.fullmatch(key) is not None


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


class InKeyChars(ScalarQuery):
    """Whether a key is spelled in key chars (:func:`in_key_chars`).

    Args:
        key: The key, any term.

    Yields:
        A bool. False for NULL or anything that is not a str.
    """

    def _compile(self, nid: int, children: tuple[Callable, ...]) -> Callable:
        (key,) = children
        return lambda rt: in_key_chars(key(rt))

    def _acompile(self, nid: int, children: tuple[Callable, ...]) -> Callable:
        (key,) = children

        async def athunk(rt: Runtime) -> object:
            return in_key_chars(await key(rt))

        return athunk


class InNameChars(ScalarQuery):
    """Whether a name is spelled in name chars (:func:`in_name_chars`). False for NULL."""

    def _compile(self, nid: int, children: tuple[Callable, ...]) -> Callable:
        (name,) = children
        return lambda rt: in_name_chars(name(rt))

    def _acompile(self, nid: int, children: tuple[Callable, ...]) -> Callable:
        (name,) = children

        async def athunk(rt: Runtime) -> object:
            return in_name_chars(await name(rt))

        return athunk
