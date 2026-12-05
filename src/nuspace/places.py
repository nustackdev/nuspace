"""Places: where a cell is, and so where its state is. ``nuspace.at``, ``Cell``, ``CellPath``.

One anchored-path grammar addresses every cell::

    /experiments/main     absolute, from the root plane
    ./notes, ../main      relative to the current cell (``.`` may be left out)
    ~p_19a...             by identity, composing with names: ~p_19a.../notes/draft

``..`` is lexical: the parent along the path you came through. Every cell
has a name, so every cell has a path; ``~id`` is the permalink anchor, for
links that survive renames and moves.

- :class:`CellPath`: pure path arithmetic, no store (``/`` join,
  ``parent``, ``name``, ``parts``, ``anchor``, ``is_absolute``,
  ``relative_to``). ``resolve(base=)`` gives the :class:`Cell` it names.
- :class:`Cell`: the runtime handle for any node, plane or leaf: the chain
  of node ids from the root, each consecutive pair an entry. Plain data
  (a tuple of ids, or a term yielding the list), picklable, the same value
  a run carries. Built by :meth:`Cell.at`, :meth:`Cell.of`; builds refs and
  reads only, the ops do the work.
- ``nuspace.at(path)`` is ``CellPath(path).resolve(base=<current>)``;
  ``nuspace.at.id(x)`` is ``Cell.of(x)``.

State lives on the node, one scope for planes and cells alike; the root
plane's is the space's. Navigation is only the path; data access is a step
on the cell it resolves to::

    nuspace.at(".").state(Counter)              the running cell's own
    nuspace.at("..").state(Prefs)               its plane's, shared by its cells
    nuspace.at("/").state(Prefs)                the space's, works everywhere
    nuspace.at("/team/summary").state(Counter)  a cell by path
    nuspace.at.id(c).state(Counter)             a node by id
    nuspace.at("..").entity(TextContent)        its plane's items of a kind

``.state(Counter)`` is the node's plain state, typed as ``Counter``;
``.entity(TextContent)`` its items of a kind, a dict by content key. Writes
go where the path points; nothing searches.

- Resolving a cell is strict: an op or a read of its chain, id, name or
  path raises :class:`~nuspace.errors.Missing` for a path that finds
  nothing.
- State through a path that finds nothing addresses nothing: a read,
  write or watch raises ``nustd.kv.NullAddressError``, as a key that read
  NULL always did. State by id (``at.id(c)``) reads the node's state
  whether or not the node is there, a removed one included.
- State not written yet reads NULL: ``.value.fallback(0)``.
- Relative paths read :class:`Here`, which ``cell_body`` holds around
  every run and exec. Outside one (a service, the CLI, a plain script) there is no
  Here and they raise ``LookupError``. :func:`inside` binds one, for tests.
- A path read from Space under a State write works inside
  ``nuspace.atomic``: it reads Space from a snapshot.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, TypeVar, cast

import nu
import nustd.kv
from nu.lang import ScalarQuery
from nuspace.errors import Missing
from nuspace.shapes.content import entries
from nuspace.shapes.node import ROOT
from nuspace.shapes.space import Space
from nuspace.shapes.state import State
from nuspace.utils import Require, Typed
from nuspace.utils.checks import text
from nuspace.utils.tree import chain_of, entry, path_of
from nustd.functools import reduce


if TYPE_CHECKING:
    from collections.abc import Callable

    from nu.lang.runtime import Runtime
    from nuspace.shapes.content import Content
    from nuspace.utils import TypedItems


__all__ = ["Cell", "CellPath", "Here", "at", "here_container", "here_id", "inside"]


S = TypeVar("S", bound=nu.Shape)


class Here(nu.Shape):
    """Where a body runs: the position ``cell_body`` binds with ``let`` around every run and exec.

    ``cell`` is the chain of node ids from root to the cell running (the
    last is its node), so relative paths and ``..`` follow the way it was
    reached. ``run`` is the kernel run it executes under: with the chain
    and the exec's restart token, the agent engine's ownership nonce.
    ``env`` is the env it runs with, what its children inherit (a parent
    may override part). No parent slot: the chain gives the place. Read
    outside a run, it raises ``LookupError``: no frame is bound.
    """

    cell = nu.ListRef.slot(str)
    run = nu.StrRef.slot()
    env = nu.DictRef.slot(object)


def here_id() -> nu.Str:
    """The running cell's node id: the last of :attr:`Here.cell`. A read of the frame."""
    return nu.Str(nu.List(Here.cell)[-1])


def here_container() -> nu.Str:
    """The plane the running cell was reached through, ``""`` for root. A read of the frame."""
    ids = nu.List(Here.cell)
    return nu.Str(nu.If(nu.Int(nu.Len(ids)) > 1, ids[-2], ""))


def inside(
    term: nu.Nu,
    *,
    cell: Cell | tuple[str, ...] | list[str] | nu.StrArg,
    run: nu.StrArg = "",
    env: dict[str, object] | nu.Nu | None = None,
) -> nu.Nu:
    """``term`` run as if inside a run of ``cell``: :class:`Here` bound around it.

    What ``cell_body`` does around every run and exec, and what a test does
    to run a cell's program, so the bare places resolve::

        nuspace.places.inside(nuspace.atomic(step), cell=("root", p, c))
        nuspace.places.inside(step, cell=c)        # an id: its canonical chain

    ``.`` is the cell, ``..`` the plane it was reached through.
    """
    if isinstance(cell, Cell):
        chain: object = cell.chain_term
    elif isinstance(cell, (tuple, list)):
        chain = nu.Literal(list(cell))
    else:
        # Read in a snapshot of its own: the term inside brackets its own access.
        chain = nustd.kv.atomic(chain_of(cell))
    held = env if isinstance(env, nu.Nu) else nu.Literal(dict(env or {}))
    return nu.let(Here, term, cell=chain, run=run, env=held)


# --- Paths ---------------------------------------------------------------------------------


#: The anchor of an absolute path.
ABSOLUTE = "/"

#: The anchor of a relative path: the current cell.
CURRENT = "."

#: What starts an identity anchor, ``~<id>``.
BY_ID = "~"

#: The lexical parent, ``..``.
UP = ".."


def parse(path: str) -> tuple[str, tuple[str, ...]]:
    """``path`` as its anchor and its parts, normalized. Pure.

    ``.`` parts drop, a name followed by ``..`` cancels, a leading ``..``
    stays (it climbs the base's chain). A trailing ``/`` is ignored.

    Raises:
        ValueError: An empty path or segment, ``~`` anywhere but first, an
            identity anchor with no id, ``..`` above an absolute root.
    """
    if not isinstance(path, str) or path == "":
        msg = f"cell path {path!r}: empty"
        raise ValueError(msg)
    if path.startswith(ABSOLUTE):
        anchor, rest = ABSOLUTE, path[1:]
    elif path.startswith(BY_ID):
        head, _, rest = path.partition("/")
        if head == BY_ID:
            msg = f"cell path {path!r}: ~ takes an id"
            raise ValueError(msg)
        anchor = head
    else:
        anchor, rest = CURRENT, path
    rest = rest.removesuffix("/")
    segments = rest.split("/") if rest else []
    return anchor, _normal(path, anchor, segments)


def _normal(path: str, anchor: str, segments: list[str]) -> tuple[str, ...]:
    """Segments with ``.`` dropped and ``name/..`` cancelled. See :func:`parse`."""
    parts: list[str] = []
    for seg in segments:
        if seg == "":
            msg = f"cell path {path!r}: an empty segment"
            raise ValueError(msg)
        if seg.startswith(BY_ID):
            msg = f"cell path {path!r}: ~ starts a path only"
            raise ValueError(msg)
        if seg == ".":
            continue
        if seg == UP and parts and parts[-1] != UP:
            parts.pop()
            continue
        if seg == UP and not parts and anchor == ABSOLUTE:
            msg = f"cell path {path!r}: nothing above /"
            raise ValueError(msg)
        parts.append(seg)
    return tuple(parts)


class _Parsed(ScalarQuery):
    """A path term parsed when it evaluates: ``[anchor, parts]``. Pure (:func:`parse`).

    Raises:
        ValueError: As :func:`parse`.
    """

    def __init__(self, path: nu.StrArg) -> None:
        super().__init__(path)

    def _compile(self, nid: int, children: tuple[Callable, ...]) -> Callable:
        (path,) = children

        def thunk(rt: Runtime) -> object:
            anchor, parts = parse(path(rt))
            return [anchor, list(parts)]

        return thunk

    def _acompile(self, nid: int, children: tuple[Callable, ...]) -> Callable:
        (path,) = children

        async def athunk(rt: Runtime) -> object:
            anchor, parts = parse(await path(rt))
            return [anchor, list(parts)]

        return athunk


class CellPath:
    """An anchored path, pure arithmetic: nothing here reads a store but :meth:`resolve`.

    ``CellPath("/team/notes")``, ``CellPath("../main")``,
    ``CellPath("~p_19a/notes")``. Normalized as :func:`parse` does, so two
    spellings of one path are equal.

    Raises:
        ValueError: A path :func:`parse` refuses.
    """

    __slots__ = ("anchor", "parts")

    anchor: str
    parts: tuple[str, ...]

    def __init__(self, path: str | CellPath) -> None:
        if isinstance(path, CellPath):
            anchor, parts = path.anchor, path.parts
        else:
            anchor, parts = parse(path)
        object.__setattr__(self, "anchor", anchor)
        object.__setattr__(self, "parts", parts)

    def __setattr__(self, name: str, value: object) -> None:
        msg = "a CellPath is immutable"
        raise AttributeError(msg)

    @classmethod
    def _of(cls, anchor: str, parts: tuple[str, ...] | list[str]) -> CellPath:
        """A path from its anchor and parts, normalized."""
        made = object.__new__(cls)
        object.__setattr__(made, "anchor", anchor)
        object.__setattr__(made, "parts", _normal(str(anchor), anchor, list(parts)))
        return made

    @property
    def is_absolute(self) -> bool:
        """Anchored at the root ``/``."""
        return self.anchor == ABSOLUTE

    @property
    def name(self) -> str:
        """The last part: the name of the cell it names, ``""`` for a bare anchor or a ``..``."""
        return self.parts[-1] if self.parts and self.parts[-1] != UP else ""

    @property
    def parent(self) -> CellPath:
        """The path one level up, lexically: ``/a/b`` to ``/a``, ``notes`` to ``.``, ``.`` to ``..``.

        Raises:
            ValueError: The path is ``/``: nothing is above the root.
        """
        return CellPath._of(self.anchor, (*self.parts, UP))

    def __truediv__(self, other: str | CellPath) -> CellPath:
        """``self`` joined with ``other``: a relative ``other`` goes under, an anchored one replaces."""
        tail = other if isinstance(other, CellPath) else CellPath(other)
        if tail.anchor != CURRENT:
            return tail
        return CellPath._of(self.anchor, (*self.parts, *tail.parts))

    def relative_to(self, other: str | CellPath) -> CellPath:
        """``self`` as a path relative to ``other``, which it must sit under, on the same anchor.

        Raises:
            ValueError: Another anchor, or ``self`` is not under ``other``.
        """
        base = other if isinstance(other, CellPath) else CellPath(other)
        n = len(base.parts)
        if base.anchor != self.anchor or self.parts[:n] != base.parts:
            msg = f"{self} is not under {base}"
            raise ValueError(msg)
        return CellPath._of(CURRENT, self.parts[n:])

    def resolve(self, base: Cell | None = None) -> Cell:
        """The :class:`Cell` this path names. Strict: one keyed get per segment, K in all.

        Args:
            base: Where a relative path starts. None: the current cell,
                read from :class:`Here` when it runs.
        """
        return Cell(
            _resolved(self.anchor, list(self.parts), base),
            node=_node_of(self.anchor, self.parts, base),
        )

    def __str__(self) -> str:
        if self.anchor == ABSOLUTE:
            return "/" + "/".join(self.parts)
        if self.anchor == CURRENT:
            return "/".join(self.parts) or "."
        return "/".join((self.anchor, *self.parts))

    def __repr__(self) -> str:
        return f"CellPath({str(self)!r})"

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, CellPath):
            return NotImplemented
        return (self.anchor, self.parts) == (other.anchor, other.parts)

    def __hash__(self) -> int:
        return hash((self.anchor, self.parts))

    def __reduce__(self) -> tuple[object, ...]:
        return (CellPath, (str(self),))


def _current() -> nu.List:
    """The current cell's chain, read from :class:`Here` when it runs."""
    return nu.List(Here.cell)


def _step(chain: nu.Nu, part: nu.Nu) -> nu.List:
    """``chain`` one segment on: ``..`` drops its last id, a name adds the child it names."""
    ids = nu.List(chain)
    up = Require(
        nu.Int(nu.Len(ids)) > 1, ids[:-1], "nothing above / in a cell path", exc_cls=Missing
    )
    names = Space.indexes.by_name[ids[-1]].ids
    child = nu.If(names.exists(), names.get_item(part, ""), "")
    down = ids + nu.List.of(
        Require(
            nu.Str(child) != "", child, text("no cell ", part, " under ", ids[-1]), exc_cls=Missing
        )
    )
    return nu.List(nu.If(nu.Str(part) == UP, up, down))


def _start(anchor: nu.StrArg, base: Cell | None) -> nu.Nu:
    """The chain a path's anchor stands for: root's, the base's, or the canonical chain of an id."""
    current = _current() if base is None else base.chain_term
    if isinstance(anchor, str):
        if anchor == ABSOLUTE:
            return nu.List.of(ROOT)
        if anchor == CURRENT:
            return current
        return chain_of(anchor[1:])
    a = nu.Str(anchor)
    return nu.If(a == ABSOLUTE, nu.List.of(ROOT), nu.If(a == CURRENT, current, chain_of(a[1:])))


def _resolved(anchor: nu.StrArg, parts: list[str] | nu.Nu, base: Cell | None) -> nu.List:
    """The chain a path names: its anchor's chain, then a keyed get per part."""
    start = _start(anchor, base)
    if isinstance(parts, list) and not parts:
        return nu.List(start)
    return nu.List(
        reduce(_step, parts if not isinstance(parts, list) else nu.Literal(parts), start)
    )


def _current_id() -> nu.Str:
    """The current cell's id, read from :class:`Here` when it runs."""
    return here_id()


def _named(node: nu.StrArg, part: str) -> nu.Str:
    """The child of ``node`` named ``part``, a ref into the name index: NULL when there is none."""
    return Space.indexes.by_name[node].ids[part]  # type: ignore[return-value]


def _named_step(chain: nu.Nu, part: nu.Nu) -> nu.List:
    """:func:`_step` for state: a name with no child adds NULL, so the path addresses nothing."""
    ids = nu.List(chain)
    up = Require(
        nu.Int(nu.Len(ids)) > 1, ids[:-1], "nothing above / in a cell path", exc_cls=Missing
    )
    down = ids + nu.List.of(Space.indexes.by_name[ids[-1]].ids[part])
    return nu.List(nu.If(nu.Str(part) == UP, up, down))


def _node_of(anchor: nu.StrArg, parts: tuple[str, ...] | nu.Nu, base: Cell | None) -> nu.StrArg:
    """The node id a path names, for its state: a NULL segment where a name finds nothing.

    The state read through it then raises ``NullAddressError``, as a key
    that read NULL always did, where the strict chain raises ``Missing``. A
    name is one point read of the name index. Leading ``..`` climb the
    strict chain, except one from the current cell: read off Here's chain.
    """
    if not isinstance(parts, tuple) or not isinstance(anchor, str):
        start = _start(anchor, base)
        listed = parts if isinstance(parts, nu.Nu) else nu.Literal(list(parts))
        return nu.Str(nu.List(reduce(_named_step, listed, start))[-1])
    ups = 0
    while ups < len(parts) and parts[ups] == UP:
        ups += 1
    if ups == 0:
        if anchor == ABSOLUTE:
            node: nu.StrArg = ROOT
        elif anchor == CURRENT:
            node = _current_id() if base is None else base.state_id
        else:
            node = anchor[1:]
    elif ups == 1 and anchor == CURRENT and base is None:
        node = nu.Str(
            Require(
                nu.Int(nu.Len(nu.List(Here.cell))) > 1,
                here_container(),
                "nothing above / in a cell path",
                exc_cls=Missing,
            )
        )
    else:
        node = nu.Str(nu.List(_resolved(anchor, list(parts[:ups]), base))[-1])
    for part in parts[ups:]:
        node = _named(node, part)
    return node


# --- Cells ---------------------------------------------------------------------------------


class Cell:
    """The runtime handle for any node: the chain of node ids from the root to it.

    Each consecutive pair of the chain is an entry key, ``(container,
    node)``; the last id is the node. Root's chain is ``("root",)``. The
    chain is a tuple of ids, or a term yielding the list of them (a path or
    an id resolved when it runs). Picklable, the same value a run carries.

    A plane is a directory cell: the same handle. Built by :meth:`at` and
    :meth:`of`, or from a chain. It builds reads and refs only; the ops in
    :mod:`nuspace.ops` take it and do the work.
    """

    __slots__ = ("_node", "chain")

    chain: tuple[str, ...] | nu.Nu
    _node: nu.StrArg | None

    def __init__(
        self, chain: tuple[str, ...] | list[str] | nu.Nu, *, node: nu.StrArg | None = None
    ) -> None:
        held = tuple(chain) if isinstance(chain, (tuple, list)) else chain
        if isinstance(held, tuple) and (not held or held[0] != ROOT):
            msg = f"a cell's chain starts at root: {held!r}"
            raise ValueError(msg)
        object.__setattr__(self, "chain", held)
        object.__setattr__(self, "_node", node)

    def __setattr__(self, name: str, value: object) -> None:
        msg = "a Cell is immutable"
        raise AttributeError(msg)

    @classmethod
    def at(cls, path: str | CellPath | nu.Nu, *, base: Cell | None = None) -> Cell:
        """The cell ``path`` names, relative paths from ``base`` (the current cell when None).

        A literal path is parsed now (``ValueError`` on a bad one); a term
        when it runs.
        """
        if isinstance(path, nu.Nu):
            parsed = nu.List(_Parsed(path))
            anchor, parts = nu.Str(parsed[0]), nu.List(parsed[1])
            return cls(_resolved(anchor, parts, base), node=_node_of(anchor, parts, base))
        return CellPath(path).resolve(base=base)

    @classmethod
    def of(cls, id: nu.StrArg, *, via: nu.StrArg | None = None) -> Cell:
        """The cell with id ``id``: through its canonical parents, or through plane ``via``.

        Canonical: a plane's one path, a linked cell's oldest live entry.
        Cost: O(depth) reads when it runs. Its state needs none:
        ``Cell.of(id).state(S)`` is the node's, read by id.

        Raises:
            Missing: When it runs: no such node, or ``via`` does not hold it.
        """
        if isinstance(id, str) and id == ROOT and via is None:
            return cls((ROOT,))
        if via is None:
            return cls(chain_of(id), node=id)
        held = Space.entries[via].children.contains(id)
        placed = chain_of(via) + nu.List.of(id)
        return cls(
            nu.List(
                Require(held, placed, text("cell ", id, " is not on plane ", via), exc_cls=Missing)
            )
        )

    @property
    def chain_term(self) -> nu.List:
        """The chain as a term, a list of ids."""
        if isinstance(self.chain, tuple):
            return nu.List(nu.Literal(list(self.chain)))
        return nu.List(self.chain)

    @property
    def id(self) -> nu.StrArg:
        """The node's id: a str for a literal chain, else a term."""
        if isinstance(self.chain, tuple):
            return self.chain[-1]
        return nu.Str(nu.List(self.chain)[-1])

    @property
    def node(self) -> nu.StrArg:
        """The node's id, as :attr:`id`."""
        return self.id

    @property
    def container(self) -> nu.StrArg | None:
        """The plane it was reached through, None for root (a literal chain of one)."""
        if isinstance(self.chain, tuple):
            return self.chain[-2] if len(self.chain) > 1 else None
        return nu.Str(nu.List(self.chain)[-2])

    @property
    def entry(self) -> tuple[nu.StrArg, nu.StrArg] | None:
        """The entry key it was reached through, ``(container, node)``; None for root."""
        container = self.container
        return None if container is None else (container, self.id)

    @property
    def parent(self) -> Cell:
        """The plane it was reached through, lexically: the chain less its last id.

        Raises:
            ValueError: Root, which has no parent (a literal chain).
        """
        if isinstance(self.chain, tuple):
            if len(self.chain) == 1:
                msg = "root has no parent"
                raise ValueError(msg)
            return Cell(self.chain[:-1])
        return Cell(nu.List(self.chain)[:-1])

    @property
    def name(self) -> nu.Str:
        """Its name, read from the entry it was reached through; ``""`` for root."""
        if isinstance(self.chain, tuple):
            if len(self.chain) == 1:
                return nu.Str("")
            return nu.Str(entry(self.chain[-2], self.chain[-1]).name)
        ids = nu.List(self.chain)
        return nu.Str(nu.If(nu.Int(nu.Len(ids)) <= 1, "", entry(ids[-2], ids[-1]).name))

    @property
    def path(self) -> nu.Str:
        """Its path, ``/`` then each entry's name: one read per level when it runs."""
        return path_of(self.chain_term)

    @property
    def permalink(self) -> CellPath | nu.Str:
        """``~<id>``: the path that survives renames and moves. A :class:`CellPath` for a literal chain."""
        if isinstance(self.chain, tuple):
            return CellPath(f"{BY_ID}{self.chain[-1]}")
        return nu.Str(BY_ID) + nu.Str(self.id)

    @property
    def state_id(self) -> nu.StrArg:
        """The node's id as its state reads it: NULL, not ``Missing``, for a path that finds nothing.

        A literal chain's last id; a cell by id, that id, unchecked; a path,
        a point read of the name index per name.
        """
        if self._node is not None:
            return self._node
        return self.id

    def state(self, shape: type[S]) -> S:
        """The node's state, typed as ``shape``: the Shape rooted at this cell. A ref.

        ``nuspace.at("..").state(Counter).value`` is
        ``Counter.value.with_parent(State.nodes[<the plane>])``: it reads and
        writes ``State.nodes[id].value`` as ``Counter.value`` declares it,
        ``.value.set(1)``, ``.value.fallback(0)``. Planes and cells alike;
        root's is the space's. Cost: O(1) to build; reading resolves the
        path, one point read per name.

        A path that finds nothing addresses nothing: a read, write or watch
        raises ``nustd.kv.NullAddressError``.
        """
        return cast("S", Typed(State.nodes[self.state_id], shape))

    def entity(self, kind: str | type[Content[Any]]) -> TypedItems:
        """The node's items of a kind, a dict ref by content key, each typed as the kind's Shape.

        ``["title"].value.set("hey")`` writes (adds if new), ``.keys()`` lists
        the node's items, ``["title"].erase()`` removes one. Today's content
        behavior, bound to this cell; the entity protocol comes next. Cost:
        O(1) to build, as :meth:`state` to read.

        Raises:
            LookupError: ``kind`` is not an installed kind, at build.
        """
        return entries(kind, self.state_id)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Cell):
            return NotImplemented
        if isinstance(self.chain, tuple) and isinstance(other.chain, tuple):
            return self.chain == other.chain
        return self.chain is other.chain

    def __hash__(self) -> int:
        return hash(self.chain) if isinstance(self.chain, tuple) else id(self.chain)

    def __reduce__(self) -> tuple[object, ...]:
        return (_cell, (self.chain, self._node))

    def __repr__(self) -> str:
        shown = "/".join(self.chain) if isinstance(self.chain, tuple) else "<resolved when run>"
        return f"<cell {shown}>"


def _cell(chain: tuple[str, ...] | nu.Nu, node: nu.StrArg | None) -> Cell:
    """A :class:`Cell` back from a pickle."""
    return Cell(chain, node=node)


class _At:
    """``nuspace.at``: ``at(path)`` and ``at.id(x)`` give a :class:`Cell`."""

    __slots__ = ()

    def __call__(self, path: str | CellPath | nu.Nu) -> Cell:
        """The cell ``path`` names, relative paths from the current cell: ``CellPath(path).resolve()``."""
        return Cell.at(path)

    def id(self, id: nu.StrArg) -> Cell:
        """The cell with this id, through its canonical parents: ``Cell.of(id)``."""
        return Cell.of(id)

    def __repr__(self) -> str:
        return "nuspace.at"


#: ``at(path)`` and ``at.id(x)`` give a cell; ``.state(Shape)`` and ``.entity(Kind)`` its data.
at = _At()
