"""``CellSurface``: the methods of a :class:`~nuspace.cell.Cell`, arithmetic and exits.

Arithmetic (``/ x``, ``[x]``, ``.parent()``) is closed list concat: a new
Cell over ``List(self) + List.of(x)``. It inspects nothing and reads
nothing.

The exits are plain nu over one :class:`~.interactions.Resolve`:
``.id``, ``.container``, ``.where``, ``.node()``, ``.entry()`` (a kv
ref), ``.state(S)``, ``.entity(K)``. Each read through an exit resolves the path again: bind
``.id`` once with ``nu.let`` to read several fields.

Imports: :mod:`.interactions` and the shapes the exits read. ``Cell``
itself (:mod:`.form`) only lazily, inside arithmetic, since the form
imports this.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, TypeVar, cast

import nu
from nu.lang import Surface
from nuspace.entity import EntityHandle, kind_of
from nuspace.shapes.space import Space
from nuspace.shapes.state import State
from nuspace.utils import Typed
from nuspace.utils.tree import entry as entry_of

from .interactions import Resolve


if TYPE_CHECKING:
    from nuspace.entity import BaseEntity
    from nuspace.shapes.node import Entry, Node

    from .form import Cell


__all__ = ["CellSurface"]


S = TypeVar("S", bound=nu.Shape)
E = TypeVar("E", bound="BaseEntity")


class CellSurface(Surface):
    """The methods of :class:`~nuspace.cell.Cell`: closed arithmetic over the segments, and the exits."""

    # --- arithmetic: one more segment, nothing read ------------------------------------------

    def __truediv__(self, segment: object) -> Cell:
        """``segment`` appended: a name, a relative or anchored path, or a term."""
        from .form import Cell

        return Cell(nu.List(self) + nu.List.of(segment))

    def __getitem__(self, segment: object) -> Cell:
        """As ``/``: ``cell["notes"]`` is ``cell / "notes"``."""
        return self / segment

    def parent(self) -> Cell:
        """``..`` appended: the container it is reached through, else the canonical one."""
        return self / ".."

    # --- exits --------------------------------------------------------------------------------

    @property
    def id(self) -> nu.Str:
        """The node's id, read when it runs."""
        return nu.Str(nu.List(Resolve(self))[1])

    @property
    def where(self) -> nu.List:
        """The entry it reaches, ``[container, node]``, the container always read. One resolve.

        Bind it once with ``nu.let`` to read both: ``.id`` and ``.container`` resolve apiece.
        """
        return nu.List(Resolve(self, container=True))

    @property
    def container(self) -> nu.Str:
        """The plane it is reached through, ``""`` for root. An id anchor's is its canonical parent."""
        return nu.Str(self.where[0])

    def node(self) -> Node:
        """The node's row, ``Space.nodes[id]``, typed as the Node shape."""
        return cast("Node", Space.nodes[self.id])

    def entry(self) -> Entry:
        """The entry it is reached through, ``Space.entries[container].children[id]``: a kv ref.

        Reads, ``.set()`` and watches work as on any entry ref. Two
        resolves, the container's and the id's; an op needing both at once
        binds ``.where`` (``nuspace.ops.node.with_entry``). Root has no
        entry: it reads NULL.
        """
        return entry_of(self.container, self.id)

    def state(self, shape: type[S]) -> S:
        """The node's state, ``State.nodes[id]``, typed as ``shape``. A ref: ``.value.set(1)``."""
        return cast("S", Typed(State.nodes[self.id], shape))

    def entity(self, kind: str | type[E]) -> EntityHandle[E]:
        """The kind's store verbs with the node bound: ``.get(key)``, ``.add(item)``, ...

        ``kind`` is the class, or its registered name (``nuverse.Text``).
        See :class:`~nuspace.entity.EntityHandle`.

        Raises:
            Missing: ``kind`` is a name no installed package registers, at build.
        """
        return EntityHandle(kind_of(kind), self.id)
