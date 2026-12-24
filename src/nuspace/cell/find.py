"""Using a selector on the store: the cells it finds below one, and whether one matches.

:class:`Find` goes down, :func:`matches` goes up. Both keep a set of the parts
that are due: the ones the next cell on the way may be. That is all they need
to remember, so a cell is visited once whatever the selector looks like.
"""

from __future__ import annotations

from functools import cached_property
from typing import TYPE_CHECKING

import nu
from nu.lang import Null, StreamQuery, is_null
from nuspace.lang.selector import parse_selector
from nuspace.store import Space

from .walk import climb


if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Mapping, Sequence

    from nu.lang.runtime import Runtime
    from nuspace.lang.selector import Part, Selector


__all__ = ["Find", "matches"]


def _as_text(value: str | float | bool) -> str | None:
    """An attribute value as a selector writes it. ``None`` for an int too long for Python to write."""
    if isinstance(value, bool):
        return "true" if value else "false"
    try:
        return str(value)
    except ValueError:
        return None


class _Texts(dict):
    """What one cell has, by the name a test asks for: a list of texts, empty when it has none.

    Each is read when it is first asked for, and once.
    """

    def __init__(self, id: str, nodes: Mapping) -> None:
        super().__init__(id=(id,))
        self._id, self._nodes = id, nodes

    @cached_property
    def _node(self) -> Mapping:
        return self._nodes[self._id]

    @cached_property
    def _attributes(self) -> Mapping:
        return self._node["attributes"]

    def __missing__(self, name: str) -> Sequence[str | None]:
        if name == "class":
            texts = self._node["cls"]
        else:
            value = self._node.get("name") if name == "name" else self._attributes.get(name)
            texts = () if value is None else (_as_text(value),)
        self[name] = texts
        return texts


def _met(due: set[int], parts: tuple[Part, ...], id: str, nodes: Mapping) -> set[int]:
    """The parts of ``due`` that the cell ``id`` is."""
    texts = _Texts(id, nodes)

    def is_part(part: Part) -> bool:
        return all(
            texts[test.name] if test.value is None else test.value in texts[test.name]
            for test in part.tests
        )

    return {n for n in due if is_part(parts[n])}


def _find(cell: str, selector: Selector, nodes: Mapping, entries: Mapping) -> Iterator[str]:
    """The cells below ``cell`` that ``selector`` finds, in tree order.

    Goes below a cell only while a part is due there.
    """
    parts = selector.parts
    last = len(parts) - 1
    # One level each: the children still to visit, and the parts they may be.
    levels = [(iter(entries[cell]["children"]), {0})]
    while levels:
        children, due = levels[-1]
        child = next(children, None)
        if child is None:
            levels.pop()
            continue
        met = _met(due, parts, child, nodes)
        if last in met:
            yield child
        below = {n for n in due if not parts[n].direct} | {n + 1 for n in met if n < last}
        if below:
            levels.append((iter(entries[child]["children"]), below))


@nu.host
def _Matches(  # noqa: N802
    cell: str | Null, selector: str | Null, nodes: Mapping, parents: Mapping
) -> bool:
    if is_null(selector):
        return False
    parts = parse_selector(selector).parts
    if parts[0].direct:
        return False
    last = len(parts) - 1
    due = {last}
    for at in climb(cell, parents):
        met = _met(due, parts, at, nodes)
        if 0 in met:
            return True
        waiting = {n for n in due if n < last and not parts[n + 1].direct}
        due = waiting | {n - 1 for n in met}
        if not due:
            break
    return False


def matches(cell: nu.StrArg, selector: nu.StrArg) -> nu.Nu:
    """Whether ``cell`` matches ``selector``, read from the cell upwards, as far as it has to.

    Nothing matches when either is NULL.
    """
    return _Matches(cell, selector, Space.nodes, Space.indexes.parents)


class Find(StreamQuery):
    """The cells below a cell that a selector finds, each once, in tree order.

    Args:
        cell: The id to start from.
        selector: The text of the selector. Nothing is found when either is NULL.

    Yields:
        Ids, one at a time: nothing is read ahead of the pull.
    """

    def __init__(self, cell: nu.StrArg, selector: nu.StrArg) -> None:
        super().__init__(cell, selector, Space.nodes, Space.entries)

    @staticmethod
    def _open(
        cell: str | Null, selector: str | Null, nodes: Mapping, entries: Mapping
    ) -> Iterator[str]:
        if is_null(selector):
            return iter(())
        parsed = parse_selector(selector)
        return iter(()) if is_null(cell) else _find(cell, parsed, nodes, entries)

    def _compile(self, nid: int, children: tuple[Callable, ...]) -> Callable:
        def thunk(rt: Runtime) -> Iterator[str]:
            return self._open(*[child(rt) for child in children])

        return thunk

    def _acompile(self, nid: int, children: tuple[Callable, ...]) -> Callable:
        async def athunk(rt: Runtime) -> Iterator[str]:
            return self._open(*[await child(rt) for child in children])

        return athunk
