"""The selector map as a fabric: bound once per process, readable from any term in it.

``load`` runs wherever a prog loads (the kernel's process, every carrier a
plane's prog places a child in), built by code that does not hold the map:
the map is the assembly's. So each process binds it once on its context,
the kernel around itself (``kernel.bound``) and every worker as it starts
(``worker_context``), and any term there reads it through
:class:`SelectorsRef`. A new process binds its own, from the same map.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
from nu.context import Fabric, FabricRef

from .parse import EVERY


if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence

    from nuspace.cell import Cell

    from .selectors import Entry


__all__ = ["Selectors", "SelectorsRef", "bound"]


def _given(
    cls: str, entry: Entry, cell: Cell, env: Mapping[str, object]
) -> tuple[nu.Transform, ...]:
    """The transforms ``entry`` gives: itself, or what its function returns for ``cell`` and ``env``."""
    if not callable(entry):
        return tuple(entry)
    given = entry(cell, env)
    if isinstance(given, (tuple, list)) and all(callable(t) for t in given):
        return tuple(given)
    msg = f"Selector '.{cls}': its function gave {given!r}, not a tuple of transforms"
    raise TypeError(msg)


class Selectors(Fabric):
    """The selector map ``load`` reads, in order, bound on the context of every process a prog loads in.

    Args:
        pairs: ``(class, entry)`` pairs, innermost first, as
            :func:`~.selectors.ordered` gives them.
    """

    def __init__(self, pairs: Sequence[tuple[str, Entry]] = ()) -> None:
        self.pairs: tuple[tuple[str, Entry], ...] = tuple((str(c), e) for c, e in pairs)

    def matching(
        self, classes: Iterable[str], cell: Cell, env: Mapping[str, object]
    ) -> tuple[nu.Transform, ...]:
        """The transforms a node with ``classes`` gets, in order, its functions asked with ``cell`` and ``env``.

        A :data:`~.parse.EVERY` entry matches every node.

        Raises:
            TypeError: A function giving something other than transforms.
        """
        held = {*classes, EVERY}
        out: list[nu.Transform] = []
        for cls, entry in self.pairs:
            if cls in held:
                out.extend(_given(cls, entry, cell, env))
        return tuple(out)


class SelectorsRef(FabricRef):
    """The :class:`Selectors` bound on the context. NULL when none is."""

    fabric = Selectors


def bound(pairs: nu.ListArg[tuple[str, Entry]] | nu.TupleArg = ()) -> nu.Provide:
    """:class:`Selectors` bound for the body: around the kernel, and in every carrier's context.

    Args:
        pairs: The pairs :func:`~.selectors.ordered` gives, or a term
            yielding them where the bracket opens.
    """
    return nu.Provide(Selectors, kwargs={"pairs": nu.Tuple(pairs)})
