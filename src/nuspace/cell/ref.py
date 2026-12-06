"""``CellRef``: a logical ref to a cell, by path. Its one child is the path; navigation is at run.

kv refs are structural: a parent chain, each level a real parent. A
CellRef is logical: it holds a path, a list of segments, and resolves it
when it runs. Any segment may be any term::

    CellRef.of("/team/notes")
    CellRef.of("/", Cache.last, "notes")        a term segment, read at run
    CellRef.of("~", node) / "../draft"          arithmetic appends a segment

Arithmetic (``/ x``, ``[x]``, ``.parent()``) returns a new CellRef with one
more segment; it inspects nothing and reads nothing. The tree grows by one
segment per step.

When it runs: the path child evaluates to a list of segments, the parse
layer (:mod:`.path`) normalizes them, the navigate layer (:mod:`.navigate`)
reads the entry they reach, and it yields the node's lazy view
(``Space.nodes[id]``). It knows neither the grammar nor the storage layout.

Exits, plain kv refs keyed by a projection of the resolved entry:
``.id``, ``.container``, ``.node()``, ``.entry()``, ``.state(S)``,
``.entity(K)``. Each read through an exit resolves the path again: bind
``.id`` once with ``nu.let`` to read several fields.

Strict: a path that finds nothing raises :class:`~nuspace.errors.Missing`
when it runs, from any exit; a malformed one raises ``ValueError``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, TypeVar, cast

import nu
from nu.lang import ScalarQuery
from nuspace.shapes.content import entries
from nuspace.shapes.space import Space
from nuspace.shapes.state import State
from nuspace.utils import Typed
from nuspace.utils.tree import entry as entry_of

from .navigate import Views, navigate
from .path import parse


if TYPE_CHECKING:
    from collections.abc import Callable

    from nu.lang.runtime import Runtime
    from nuspace.shapes.content import Content
    from nuspace.shapes.node import Entry, Node
    from nuspace.utils import TypedItems

    from .navigate import Tree


__all__ = ["CellRef"]


S = TypeVar("S", bound=nu.Shape)


def _segments(value: object) -> list[object]:
    """The path child's value as a list of segments."""
    if not isinstance(value, (list, tuple)):
        msg = f"a cell path is a list of segments, got {value!r}"
        raise TypeError(msg)
    return list(value)


def _view(path: object, tree: Tree) -> object:
    """The node's lazy view: what a CellRef yields."""
    _, node = navigate(parse(_segments(path)), tree)
    return tree.nodes[node]  # type: ignore[index]


def _id(path: object, tree: Tree) -> str:
    return navigate(parse(_segments(path)), tree)[1]


def _container(path: object, tree: Tree) -> str:
    return navigate(parse(_segments(path)), tree, container=True)[0] or ""


class CellRef(ScalarQuery):
    """A cell by path: one child, the list of segments; resolved when it runs.

    Build with :meth:`of` or :meth:`of_entry`. Yields the node's lazy view.

    Raises:
        Missing: When it runs: nothing at the path.
        ValueError: When it runs: a path the grammar refuses.
    """

    def __init__(self, segments: tuple[object, ...]) -> None:
        if not segments:
            msg = "a cell path takes at least one segment"
            raise ValueError(msg)
        self._segments: tuple[object, ...] = segments
        """The segments as given, literals and terms: what arithmetic appends to."""
        super().__init__(nu.List.of(*segments), Views())

    # --- constructors -------------------------------------------------------------------------

    @classmethod
    def of(cls, *segments: object) -> CellRef:
        """The cell at ``segments``, each a string, a list of ids (an entry), or a term yielding one.

        ``CellRef.of("/team/notes")``, ``CellRef.of("~", node)``,
        ``CellRef.of("/", plane_name, "notes")``. Parsed when it runs.
        """
        return cls(segments)

    @classmethod
    def of_entry(cls, container: nu.StrArg, node: nu.StrArg) -> CellRef:
        """``node`` as reached through plane ``container`` (``""`` for root)."""
        if isinstance(container, str) and isinstance(node, str):
            return cls(([container, node] if container else [node],))
        return cls((nu.List.of(container, node),))

    # --- arithmetic: one more segment, nothing read ------------------------------------------

    def __truediv__(self, segment: object) -> CellRef:
        """``segment`` appended: a name, a relative or anchored path, or a term."""
        return CellRef((*self._segments, segment))

    def __getitem__(self, segment: object) -> CellRef:
        """As ``/``: ``cell["notes"]`` is ``cell / "notes"``."""
        return CellRef((*self._segments, segment))

    def parent(self) -> CellRef:
        """``..`` appended: the container it is reached through, else the canonical one."""
        return CellRef((*self._segments, ".."))

    # --- exits --------------------------------------------------------------------------------

    @property
    def id(self) -> nu.Str:
        """The node's id, read when it runs."""
        return nu.Str(_Projection(self, _id))

    @property
    def container(self) -> nu.Str:
        """The plane it is reached through, ``""`` for root. An id anchor's is its canonical parent."""
        return nu.Str(_Projection(self, _container))

    def node(self) -> Node:
        """The node's row, ``Space.nodes[id]``, typed as the Node shape."""
        return cast("Node", Space.nodes[self.id])

    def entry(self) -> Entry:
        """The entry it is reached through, ``Space.entries[container].children[id]``.

        Two reads of the path, the container's and the id's. Root has none: it reads NULL.
        """
        return entry_of(self.container, self.id)

    def state(self, shape: type[S]) -> S:
        """The node's state, ``State.nodes[id]``, typed as ``shape``. A ref: ``.value.set(1)``."""
        return cast("S", Typed(State.nodes[self.id], shape))

    def entity(self, kind: str | type[Content[Any]]) -> TypedItems:
        """The node's items of a kind, a dict by content key, each typed as the kind's Shape.

        Raises:
            LookupError: ``kind`` is not an installed kind, at build.
        """
        return entries(kind, self.id)

    # --- compile ------------------------------------------------------------------------------

    def _compile(self, nid: int, children: tuple[Callable, ...]) -> Callable:
        path, views = children

        def thunk(rt: Runtime) -> object:
            return _view(path(rt), views(rt))

        return thunk

    def _acompile(self, nid: int, children: tuple[Callable, ...]) -> Callable:
        path, views = children

        async def athunk(rt: Runtime) -> object:
            return _view(await path(rt), await views(rt))

        return athunk


class _Projection(ScalarQuery):
    """One field of the entry a :class:`CellRef` resolves to, over the same two children."""

    def __init__(self, cell: CellRef, read: Callable[[object, Tree], object]) -> None:
        self._project = read
        super().__init__(*cell._children)

    def _compile(self, nid: int, children: tuple[Callable, ...]) -> Callable:
        path, views = children
        read = self._project

        def thunk(rt: Runtime) -> object:
            return read(path(rt), views(rt))

        return thunk

    def _acompile(self, nid: int, children: tuple[Callable, ...]) -> Callable:
        path, views = children
        read = self._project

        async def athunk(rt: Runtime) -> object:
            return read(await path(rt), await views(rt))

        return athunk
