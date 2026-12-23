"""Using a selector on the store: the cells it finds below one, and whether one matches.

:class:`Find` goes down, :class:`Matches` goes up. Both keep a set of the parts
that are due: the ones the next cell on the way may be. That is all they need
to remember, so a cell is read once whatever the selector looks like.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

from nu.lang import ScalarQuery, StreamQuery
from nuspace.lang.selector import Attribute, Class, Id, Name, parse_selector
from nuspace.store import Space


if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Mapping

    import nu
    from nu.lang.runtime import Runtime
    from nuspace.lang.selector import Part, Selector, Test


__all__ = ["Find", "Matches"]


def _as_text(value: object) -> str:
    """An attribute value as a selector writes it: text as it is, anything else as JSON."""
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, default=str)


def _holds(test: Test, id: str, nodes: Mapping) -> bool:
    """Whether the cell ``id`` has what ``test`` asks for."""
    match test:
        case Id(wanted):
            return id == wanted
        case Name(name):
            return nodes[id].get("name") == name
        case Class(name):
            return name in nodes[id]["cls"]
        case Attribute(name, value):
            attributes = nodes[id]["attributes"]
            return name in attributes and (value is None or _as_text(attributes[name]) == value)


def _met(due: set[int], parts: tuple[Part, ...], id: str, nodes: Mapping) -> set[int]:
    """The parts of ``due`` that the cell ``id`` is."""
    return {n for n in due if all(_holds(test, id, nodes) for test in parts[n].tests)}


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


def _matches(cell: str, selector: Selector, nodes: Mapping, parents: Mapping) -> bool:
    """Whether ``cell`` matches ``selector``, read from the cell upwards."""
    parts = selector.parts
    last = len(parts) - 1
    if parts[0].direct:
        return False
    at, due = cell, {last}
    while at is not None and due:
        met = _met(due, parts, at, nodes)
        if 0 in met:
            return True
        waiting = {n for n in due if n < last and not parts[n + 1].direct}
        at, due = parents.get(at), waiting | {n - 1 for n in met}
    return False


class Find(StreamQuery):
    """The cells below a cell that a selector finds, each once, in tree order.

    Args:
        cell: The id to start from. NULL finds nothing.
        selector: The text of the selector.

    Yields:
        Ids, one at a time: nothing is read ahead of the pull.
    """

    def __init__(self, cell: nu.StrArg, selector: nu.StrArg) -> None:
        super().__init__(cell, selector, Space.nodes, Space.entries)

    def _compile(self, nid: int, children: tuple[Callable, ...]) -> Callable:
        def thunk(rt: Runtime) -> Iterator[str]:
            cell, selector, nodes, entries = (child(rt) for child in children)
            return _find(cell, parse_selector(selector), nodes, entries) if cell else iter(())

        return thunk

    def _acompile(self, nid: int, children: tuple[Callable, ...]) -> Callable:
        async def athunk(rt: Runtime) -> Iterator[str]:
            cell, selector, nodes, entries = [await child(rt) for child in children]
            return _find(cell, parse_selector(selector), nodes, entries) if cell else iter(())

        return athunk


class Matches(ScalarQuery):
    """Whether a cell matches a selector. Reads the cell and its ancestors, as far as it has to.

    Args:
        cell: The id of the cell. NULL matches nothing.
        selector: The text of the selector.
    """

    def __init__(self, cell: nu.StrArg, selector: nu.StrArg) -> None:
        super().__init__(cell, selector, Space.nodes, Space.indexes.parents)

    def _compile(self, nid: int, children: tuple[Callable, ...]) -> Callable:
        def thunk(rt: Runtime) -> bool:
            cell, selector, nodes, parents = (child(rt) for child in children)
            return bool(cell) and _matches(cell, parse_selector(selector), nodes, parents)

        return thunk

    def _acompile(self, nid: int, children: tuple[Callable, ...]) -> Callable:
        async def athunk(rt: Runtime) -> bool:
            cell, selector, nodes, parents = [await child(rt) for child in children]
            return bool(cell) and _matches(cell, parse_selector(selector), nodes, parents)

        return athunk
