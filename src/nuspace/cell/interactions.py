"""The cell package's one interaction: :class:`Resolve`, a path to the entry it reaches.

Holds the only node that reads the store for a cell. Its children are the
path term and Space's four refs, so whatever holds it carries those reads
on its tree (a bracket sees a Space read). When it runs it parses the
segments (:mod:`.path`) and navigates them (:mod:`.navigate`).

Imports: :mod:`.path`, :mod:`.navigate`, Space's shape. Nothing above it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nu.lang import ScalarQuery
from nuspace.shapes.space import Space

from .navigate import Tree, navigate
from .path import parse


if TYPE_CHECKING:
    from collections.abc import Callable

    import nu
    from nu.lang.runtime import Runtime


__all__ = ["Resolve"]


def _segments(value: object) -> list[object]:
    """The path's value as a list of segments."""
    if not isinstance(value, (list, tuple)):
        msg = f"a cell path is a list of segments, got {value!r}"
        raise TypeError(msg)
    return list(value)


def _resolve(path: object, tree: Tree, container: bool) -> list[str]:
    above, node = navigate(parse(_segments(path)), tree, container=container)
    return [above or "", node]


class Resolve(ScalarQuery):
    """The entry a cell path reaches, ``[container, node]``. Children: the path and Space's four refs.

    The container of an id anchor (its canonical parent, O(links) reads)
    is read only when ``container`` asks for it; else it comes back ``""``.

    Raises:
        Missing: When it runs: nothing at the path.
        ValueError: When it runs: a path the grammar refuses.
        TypeError: When it runs: the path is not a list.
    """

    def __init__(self, path: nu.ListArg, *, container: bool = False) -> None:
        self._container = container
        super().__init__(
            path, Space.nodes, Space.entries, Space.indexes.by_name, Space.indexes.by_node
        )

    def _compile(self, nid: int, children: tuple[Callable, ...]) -> Callable:
        path, *views = children
        container = self._container

        def thunk(rt: Runtime) -> list[str]:
            return _resolve(path(rt), Tree(*(view(rt) for view in views)), container)

        return thunk

    def _acompile(self, nid: int, children: tuple[Callable, ...]) -> Callable:
        path, *views = children
        container = self._container

        async def athunk(rt: Runtime) -> list[str]:
            held = await path(rt)
            return _resolve(held, Tree(*[await view(rt) for view in views]), container)

        return athunk
