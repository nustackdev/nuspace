"""Nodes under fixed ids, for tests that name what they make: the kernel's private path.

Adds mint their ids; a test that wants to say ``"p"`` for the plane it
made takes this path, the one ``/.init`` takes. Same args as
``nuspace.plane.add`` and ``nuspace.cell.add``, plus ``id``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from nuspace.ops import node
from nuspace.shapes.node import CELL, PLANE


if TYPE_CHECKING:
    import nu


def plane(parent: nu.StrArg, prog: nu.StrArg, *, id: str, **kw: Any) -> nu.Nu:
    """A plane under ``id``, as ``nuspace.plane.add`` makes it."""
    return node.add(PLANE, parent, prog, _id=id, **kw)


def cell(plane: nu.StrArg, prog: nu.StrArg, *, id: str, **kw: Any) -> nu.Nu:
    """A cell under ``id``, as ``nuspace.cell.add`` makes it."""
    return node.add(CELL, plane, prog, _id=id, **kw)
