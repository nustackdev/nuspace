"""Rules the kernel tests bind. A module of its own so a carrier can import it.

A rule crosses into every carrier inside its context, so pickle has to find
its class by module name there. ``tests/_lib`` is on ``sys.path`` (pytest's
``pythonpath``), and spawned carriers inherit it.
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
    """What :class:`Mark` appends to in the running cell's state: which rules ran, outermost first."""

    s = nustd.kv.StrRef.slot()


class Tagged:
    """Reads its namespace, ``env["tag"]``: the program in a :class:`Tag` frame holding it. None: no wrap."""

    def __call__(self, term: nu.Nu, cell: object, env: Mapping[str, object]) -> nu.Nu:
        if "tag" not in env:
            return term
        return nu.let(Tag, term, value=str(env["tag"]))


class Mark:
    """Appends ``name`` to the cell's :class:`Trail` before the program runs.

    Brackets its own write: nothing brackets a program for it.
    """

    def __init__(self, name: str) -> None:
        self.name = name

    def __call__(self, term: nu.Nu, cell: object, env: Mapping[str, object]) -> nu.Nu:
        trail = nuspace.at(".").state(Trail).s
        return nuspace.atomic(trail.set(nu.Str(trail.fallback("")) + self.name)) >> term


class Boom:
    """Raises as it rewrites: the cell loading fails."""

    def __call__(self, term: nu.Nu, cell: object, env: Mapping[str, object]) -> nu.Nu:
        msg = "rule boom"
        raise RuntimeError(msg)
