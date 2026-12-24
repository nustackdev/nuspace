"""From an id or a path to a cell, and from a cell up to the top.

Each walk is one atom: plain Python over the stored views.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
from nu.lang import Null, is_null
from nuspace.errors import Missing
from nuspace.lang.path import UP, parse_path
from nuspace.store import ROOT, Space


if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping


__all__ = ["climb", "follow", "known", "look_up", "path_to", "upwards"]


def climb(cell: str | Null, parents: Mapping) -> Iterator[str]:
    """``cell``, its parent, and so on up. Nothing when it is NULL."""
    at = None if is_null(cell) else cell
    while at is not None:
        yield at
        at = parents.get(at)


@nu.host
def _LookUp(id: str | Null, nodes: Mapping) -> str | Null:  # noqa: N802
    return id if is_null(id) or id in nodes else Null(str(id))


@nu.host
def _Known(cell: str | Null, nodes: Mapping) -> str:  # noqa: N802
    if is_null(cell):
        msg = f"no cell {cell.hint or repr(cell)}"
        raise Missing(msg)
    if cell not in nodes:
        msg = f"no cell {cell}"
        raise Missing(msg)
    return cell


@nu.host
def _Follow(  # noqa: N802
    path: str | Null, start: str | Null, parents: Mapping, by_name: Mapping
) -> str | Null:
    if is_null(path):
        return Null(f"at the path {path!r}")
    parsed = parse_path(path)
    at = ROOT if parsed.absolute else start
    if is_null(at):
        return at
    for step in parsed.steps:
        there = parents.get(at) if step == UP else by_name[at]["ids"].get(step)
        if there is None:
            return Null(f"at {path}: no {step} in {at}")
        at = there
    return at


@nu.host
def _Upwards(cell: str | Null, parents: Mapping) -> list[str]:  # noqa: N802
    return list(climb(cell, parents))


@nu.host
def _PathTo(cell: str | Null, nodes: Mapping, parents: Mapping) -> str | Null:  # noqa: N802
    if is_null(cell):
        return cell
    *line, top = climb(cell, parents)
    if top != ROOT:
        return Null(f"{cell}, which is detached and has no path")
    return "/" + "/".join(nodes[id]["name"] for id in reversed(line))


def look_up(id: nu.StrArg) -> nu.Nu:
    """``id`` when it is a cell, else a NULL that names it."""
    return _LookUp(id, Space.nodes)


def known(cell: nu.StrArg) -> nu.Nu:
    """The id of ``cell``, for what needs one.

    Raises:
        Missing: It is NULL, a ``Cell`` that leads nowhere, or an id that is no cell.
    """
    return _Known(cell, Space.nodes)


def follow(path: nu.StrArg, start: nu.StrArg) -> nu.Nu:
    """The id ``path`` leads to from ``start``, else a NULL that says which step led nowhere."""
    return _Follow(path, start, Space.indexes.parents, Space.indexes.by_name)


def upwards(cell: nu.StrArg) -> nu.List:
    """The ids of ``cell``, its parent, and so on up to the top. Empty when it is NULL."""
    return nu.List(_Upwards(cell, Space.indexes.parents))


def path_to(cell: nu.StrArg) -> nu.Nu:
    """The path that leads to ``cell`` from the root, NULL when it is detached."""
    return _PathTo(cell, Space.nodes, Space.indexes.parents)
