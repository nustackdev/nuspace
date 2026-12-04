"""Nu interactions nuspace needs and nu does not have yet. Generic: nothing here knows a plane.

- :class:`MintId`: a fresh time ordered id, minted each time it evaluates.
- :class:`InKeyChars`: whether a key is spelled in key chars.
- :class:`Require`: a value, or a raise when a condition does not hold. The
  query form of ``IfDo(check, Raise)``, for a read that must yield.
- :class:`Iterate`: a value stepped until a condition holds, as a query:
  a walk of unknown length (up a tree, along a chain) that yields its end.
- :class:`MintName`: a fresh generated name, ``happy-pink-zebra``.

Each is hand written rather than ``nu.host``, so a term holding it pickles.
"""

from __future__ import annotations

import itertools
import random
import re
import time
import uuid
from typing import TYPE_CHECKING

from nu.lang import ScalarQuery, is_null
from nu.lang.binding import Binding


if TYPE_CHECKING:
    from collections.abc import Callable

    import nu
    from nu.lang.runtime import Runtime


__all__ = [
    "KEY_CHARS",
    "InKeyChars",
    "Iterate",
    "MintId",
    "MintName",
    "Require",
    "in_key_chars",
    "mint_name",
    "mint_ordered_id",
]


_ORDER_COUNTER = itertools.count()

#: A key's spelling, the key chars: letters of either case, digits, ``_`` and ``-``,
#: one at least. No ``/``. Keys are case-sensitive: ``Notes`` and ``notes`` are two keys.
KEY_CHARS = re.compile(r"[A-Za-z0-9_-]+")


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


class Require(ScalarQuery):
    """``value`` when ``cond`` holds, else raise ``exc_cls(msg)``.

    ``Raise`` is a flow, so it cannot sit where a value goes. A read that
    must refuse (eg the title of a plane that is not there) yields through
    this instead. ``value`` is read only when ``cond`` holds, ``msg`` only
    when it does not.

    Args:
        cond: What must hold. NULL counts as not holding.
        value: What it yields when it does.
        msg: The error's message, any term.
        exc_cls: The error raised, a config child.

    Example:
        Require(Space.planes.contains(p), Space.planes[p].name, "no plane", exc_cls=Missing)
    """

    def __init__(
        self, cond: nu.Nu, value: object, msg: object, *, exc_cls: type[BaseException] | nu.Nu
    ) -> None:
        super().__init__(cond, value, msg, exc_cls)

    def _compile(self, nid: int, children: tuple[Callable, ...]) -> Callable:
        cond, value, msg, exc_cls = children

        def thunk(rt: Runtime) -> object:
            if cond(rt):
                return value(rt)
            raise exc_cls(rt)(msg(rt))

        return thunk

    def _acompile(self, nid: int, children: tuple[Callable, ...]) -> Callable:
        cond, value, msg, exc_cls = children

        async def athunk(rt: Runtime) -> object:
            if await cond(rt):
                return await value(rt)
            raise (await exc_cls(rt))(await msg(rt))

        return athunk


class Iterate(ScalarQuery):
    """``initial`` stepped by ``step`` until ``until`` holds; yields the value it stops at.

    ``step`` and ``until`` are lambdas over the current value, called once
    at construction with a ref to it (as ``nustd.functools.reduce``'s
    function is): each builds a query, run per step. ``until`` is checked
    first, so a value that holds already is yielded as is, with no step.
    The steps may read stores: a walk up a tree is one read per step.

    Args:
        initial: The starting value, any term.
        step: ``lambda value: next_value``.
        until: ``lambda value: Bool``. NULL counts as not holding.
        limit: The most steps taken; past it, a raise. A guard against a
            walk that never ends, which a sound store never takes.

    Raises:
        RuntimeError: ``until`` did not hold within ``limit`` steps.
    """

    def __init__(
        self, initial: object, step: object, until: object, *, limit: int = 10_000
    ) -> None:
        body, self._step = Binding.of_lambda("Iterate", step, 1)
        done, self._until = Binding.of_lambda("Iterate", until, 1)
        self._limit = limit
        super().__init__(initial, body, done)

    def _compile(self, nid: int, children: tuple[Callable, ...]) -> Callable:
        initial, step, until = children
        sb, ub, limit = self._step, self._until, self._limit

        def thunk(rt: Runtime) -> object:
            value = initial(rt)
            for _ in range(limit):
                if until(rt.on(ub.push(rt.ctx, value))) is True:
                    return value
                value = step(rt.on(sb.push(rt.ctx, value)))
            raise RuntimeError(f"Iterate: no end within {limit} steps")

        return thunk

    def _acompile(self, nid: int, children: tuple[Callable, ...]) -> Callable:
        initial, step, until = children
        sb, ub, limit = self._step, self._until, self._limit

        async def athunk(rt: Runtime) -> object:
            value = await initial(rt)
            for _ in range(limit):
                if await until(rt.on(ub.push(rt.ctx, value))) is True:
                    return value
                value = await step(rt.on(sb.push(rt.ctx, value)))
            raise RuntimeError(f"Iterate: no end within {limit} steps")

        return athunk


_MOODS = (
    "able",
    "bold",
    "brave",
    "bright",
    "busy",
    "calm",
    "clever",
    "cosy",
    "crisp",
    "curious",
    "daring",
    "eager",
    "fair",
    "fancy",
    "fond",
    "gentle",
    "glad",
    "grand",
    "happy",
    "humble",
    "jolly",
    "keen",
    "kind",
    "lively",
    "lucky",
    "merry",
    "mighty",
    "neat",
    "nimble",
    "noble",
    "plucky",
    "polite",
    "proud",
    "quick",
    "quiet",
    "rapid",
    "sharp",
    "shy",
    "sleek",
    "smart",
    "snug",
    "steady",
    "sunny",
    "swift",
    "tidy",
    "witty",
    "wise",
    "zesty",
)
_COLORS = (
    "amber",
    "azure",
    "beige",
    "black",
    "blue",
    "bronze",
    "coral",
    "cream",
    "cyan",
    "gold",
    "green",
    "grey",
    "indigo",
    "ivory",
    "jade",
    "lilac",
    "lime",
    "mint",
    "navy",
    "ochre",
    "olive",
    "orange",
    "pink",
    "plum",
    "red",
    "rose",
    "ruby",
    "sand",
    "silver",
    "teal",
    "violet",
    "white",
)
_ANIMALS = (
    "badger",
    "bat",
    "bear",
    "beaver",
    "bison",
    "camel",
    "cat",
    "crane",
    "crow",
    "deer",
    "dingo",
    "dog",
    "dove",
    "eagle",
    "eel",
    "elk",
    "falcon",
    "ferret",
    "finch",
    "fox",
    "gecko",
    "goat",
    "goose",
    "hare",
    "hawk",
    "heron",
    "ibis",
    "koala",
    "lemur",
    "lion",
    "llama",
    "lynx",
    "marten",
    "mole",
    "moose",
    "newt",
    "otter",
    "owl",
    "panda",
    "puffin",
    "quail",
    "raven",
    "robin",
    "seal",
    "shrew",
    "sloth",
    "swan",
    "tapir",
    "tiger",
    "toad",
    "trout",
    "viper",
    "walrus",
    "wolf",
    "wombat",
    "yak",
    "zebra",
)

_RANDOM = random.SystemRandom()


def mint_name() -> str:
    """A generated name like ``happy-pink-zebra``: lowercase words and dashes, never a ``.`` or ``~`` first."""
    return "-".join(_RANDOM.choice(words) for words in (_MOODS, _COLORS, _ANIMALS))


class MintName(ScalarQuery):
    """A fresh :func:`mint_name`, minted each time it is evaluated. Not checked for clashes.

    Yields:
        The name, a str.
    """

    def __init__(self) -> None:
        super().__init__()

    def _compile(self, nid: int, children: tuple[Callable, ...]) -> Callable:
        return lambda rt: mint_name()

    def _acompile(self, nid: int, children: tuple[Callable, ...]) -> Callable:
        async def athunk(rt: Runtime) -> object:
            return mint_name()

        return athunk
