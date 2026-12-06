"""Selector entries the kernel tests bind. A module of its own so a carrier can import it.

The selector map crosses into every carrier inside its context. cloudpickle
pickles an importable class by reference, so a carrier imports it here.
``tests/_lib`` is on ``sys.path`` (pytest's ``pythonpath``), and spawned
carriers inherit it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nuspace
import nustd.kv


if TYPE_CHECKING:
    from collections.abc import Mapping


class Tag(nu.Shape):
    """What :class:`Tagged` holds in a frame around a program, for the program to read."""

    value = nu.StrRef.slot()


class Trail(nu.Shape):
    """What :class:`Mark` appends to in the running cell's state: which transforms ran, outermost first."""

    s = nustd.kv.StrRef.slot()


class Tagged:
    """An entry reading its namespace, ``env["tag"]``: the program in a :class:`Tag` frame holding it. None: no transform."""

    def __call__(self, cell: object, env: Mapping[str, object]) -> tuple[nu.Transform, ...]:
        if "tag" not in env:
            return ()
        value = str(env["tag"])
        return (lambda term: nu.let(Tag, term, value=value),)


class Mark:
    """A transform appending ``name`` to the cell's :class:`Trail` before the program runs.

    Brackets its own write: nothing brackets a program for it.
    """

    def __init__(self, name: str) -> None:
        self.name = name

    def __call__(self, term: nu.Nu) -> nu.Nu:
        trail = nuspace.Cell.from_entry(nuspace.Here.cell).state(Trail).s
        return nuspace.atomic(trail.set(nu.Str(trail.fallback("")) + self.name)) >> term


class Boom:
    """A transform that raises as it rewrites: the cell loading fails."""

    def __call__(self, term: nu.Nu) -> nu.Nu:
        msg = "selector boom"
        raise RuntimeError(msg)
