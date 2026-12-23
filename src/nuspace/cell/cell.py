"""``Cell``: a term that says how to reach one cell.

It yields the id of the cell, looked up again on every use, or NULL when there
is none. So a ``Cell`` goes wherever an id goes::

    ideas = Cell.from_path("/team/ideas")
    ideas.name.fallback("nothing there")
    attach(ideas, Cell.from_id("h1").parent())

Every read has its own ``atomic``, so it sees one state of the space, and is
part of a bigger ``atomic`` around it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import nu
import nustd.kv as kv
from nu.lang import Form, Null, Surface
from nuspace.lang.path import UP, parse_path
from nuspace.lang.selector import parse_selector
from nuspace.ops import watch
from nuspace.store import ROOT, Space
from nustd.functools import reduce
from nustd.itertools import accumulate, islice, repeat, takewhile

from .find import Find, Matches


if TYPE_CHECKING:
    from collections.abc import Callable


__all__ = ["Cell"]


def _from_root(path: str) -> str:
    """``path``, refused when it does not start at the root."""
    if not parse_path(path).absolute:
        msg = f"path {path!r} has no start: use .at({path!r}) on the cell it starts from"
        raise ValueError(msg)
    return path


def _check(text: nu.StrArg, check: Callable[[str], object]) -> None:
    """Run ``check`` now on text that is known now. A term is checked when it runs."""
    if isinstance(text, str):
        check(text)


_FromRoot = nu.host(_from_root, name="FromRoot")


@nu.host
def _Steps(path: str) -> tuple[str, ...]:  # noqa: N802
    """The steps of ``path``."""
    return parse_path(path).steps


@nu.host
def _Nowhere(*where: object) -> Null:  # noqa: N802
    """No cell: a NULL that says where it was looked for."""
    return Null("".join(map(str, where)))


def _follow(start: Cell, path: nu.StrArg) -> nu.Nu:
    """The id ``path`` leads to from ``start``. The first step that leads nowhere ends it."""
    indexes = Space.indexes

    def walk(to: nu.Ref) -> nu.Nu:
        def step(at: nu.Ref, name: nu.Ref) -> nu.Nu:
            there = nu.If(name == UP, indexes.parents[at], indexes.by_name[at].ids[name])
            nowhere = _Nowhere("at ", to, ": no ", name, " in ", at)
            return nu.If(at.is_null(), at, nu.Fallback(there, nowhere))

        return reduce(step, _Steps(to), nu.If(nu.Str(to).startswith("/"), ROOT, start))

    return nu.let(walk, to=path)


def _upwards(cell: nu.StrArg) -> nu.Iterator:
    """``cell``, its parent, and so on up. Nothing when ``cell`` is ``""``."""
    line = accumulate(repeat(cell), lambda at, _: Space.indexes.parents.get_item(at, ""))
    return takewhile(lambda at: at != "", line)


class Cell(Surface, Form[str]):
    """One cell, or none. Yields its id, or NULL.

    Make one with :meth:`from_path` or :meth:`from_id`, or from another with
    :meth:`at` and :meth:`parent`.

    When there is no cell, ``exists()`` is false, properties read NULL so
    ``.fallback(...)`` works, streams are empty and nothing matches. A change
    or a watch raises :class:`~nuspace.errors.Missing`, saying where it looked.

    Streams yield ids. ``Cell.from_id`` makes a cell of one:
    ``cell.children().map(lambda id: Cell.from_id(id).name)``. A stream reads
    as it is pulled and keeps one snapshot open until it is drained, so all of
    it is one state of the space:

    - on its own, a loop over it may change the space. It goes on yielding what
      was there when it started.
    - inside an ``atomic`` it reads what that ``atomic`` writes. Take
      ``.to_list()`` first and change after.
    - don't wait in a loop over it: the snapshot stays open meanwhile.
    """

    @classmethod
    def from_path(cls, path: nu.StrArg) -> Cell:
        """The cell at ``path``, which starts with ``/``.

        Raises:
            ValueError: Not a path, or a relative one. At build when the text is known then.
        """
        _check(path, _from_root)
        return cls(ROOT).at(_FromRoot(path))

    @classmethod
    def from_id(cls, id: nu.StrArg) -> Cell:
        """The cell with this id, attached or not."""

        def body(id: nu.Ref) -> nu.Nu:
            return nu.If(Space.nodes.contains(id), id, _Nowhere(id))

        return cls(kv.atomic(nu.let(body, id=nu.Fallback(id, ""))))

    def at(self, path: nu.StrArg) -> Cell:
        """The cell ``path`` leads to from this one. One that starts with ``/`` starts at the root.

        Raises:
            ValueError: Not a path. At build when the text is known then.
        """
        _check(path, parse_path)
        return Cell(kv.atomic(_follow(self, path)))

    @property
    def _key(self) -> nu.Nu:
        """The id, ``""`` when there is no cell. Nothing is ever stored under ``""``."""
        return nu.Fallback(self, "")

    # --- what it has ---

    def exists(self) -> nu.Bool:
        """Whether there is a cell."""
        return self.is_null().not_()

    @property
    def id(self) -> nu.Str:
        """Its id."""
        return nu.Str(self)

    @property
    def name(self) -> nu.Str:
        """Its name. NULL while it has none."""
        return nu.Str(kv.atomic(Space.nodes[self._key].name))

    @property
    def cls(self) -> nu.List:
        """Its class, a list."""
        return nu.List(kv.atomic(Space.nodes[self._key].cls))

    @property
    def attributes(self) -> nu.Dict:
        """Its attributes, a dict."""
        return nu.Dict(kv.atomic(Space.nodes[self._key].attributes))

    def path(self) -> nu.Str:
        """The path that leads to it from the root. NULL when none does: the cell is detached."""

        def body(line: nu.Ref) -> nu.Nu:
            ids = nu.List(line)
            names = ids[:-1].reversed().map(lambda id: Space.nodes[id].name).to_list()
            return nu.If(ids.contains(ROOT), nu.Str("/") + nu.Str("/").join(names), nu.NullForm())

        return nu.Str(kv.atomic(nu.let(body, line=_upwards(self._key).to_list())))

    # --- walking ---

    def parent(self) -> Cell:
        """The cell it is in. None for root and a cell with no entry."""
        return self.at(UP)

    def children(self) -> nu.Iterator:
        """The ids directly inside it, in order."""
        return self.select("> *")

    def siblings(self) -> nu.Iterator:
        """The ids of the other children of its parent, in order."""

        def body(me: nu.Ref) -> nu.Nu:
            return Cell.from_id(me).parent().children().filter(lambda id: id != me)

        return nu.Iterator(kv.atomic(nu.let(body, me=self._key)))

    def ancestors(self) -> nu.Iterator:
        """The ids above it: its parent first, the top last."""
        return nu.Iterator(kv.atomic(islice(_upwards(self._key), 1, None)))

    def descendants(self) -> nu.Iterator:
        """The ids of all cells below it, in tree order."""
        return self.select("*")

    # --- selectors ---

    def select(self, selector: nu.StrArg) -> nu.Iterator:
        """The ids of the descendants ``selector`` finds, in tree order, each once.

        Reads only where a match can still be: ``> .web`` reads the children
        and nothing below them. Stops reading when the stream is no longer pulled.

        Raises:
            ValueError: Not a selector. At build when the text is known then.
        """
        _check(selector, parse_selector)
        return nu.Iterator(kv.atomic(Find(self, selector)))

    def matches(self, selector: nu.StrArg) -> nu.Bool:
        """Whether this cell is what ``selector`` describes, with all its ancestors to match on.

        One that starts with ``>`` matches nothing: it needs a cell to start from.

        Raises:
            ValueError: Not a selector. At build when the text is known then.
        """
        _check(selector, parse_selector)
        return nu.Bool(kv.atomic(Matches(self, selector)))

    # --- watching ---

    def on_change(self) -> nu.Nu[Any]:
        """Told when its name, class or attributes change. See :mod:`nuspace.ops.watch`."""
        return watch.on_change(self)

    def on_entry_change(self) -> nu.Nu[Any]:
        """Told when it is attached, moved, reordered or detached. See :mod:`nuspace.ops.watch`."""
        return watch.on_entry_change(self)

    def on_children_change(self) -> nu.Nu[Any]:
        """Told when a child is attached, moved, reordered or detached. See :mod:`nuspace.ops.watch`."""
        return watch.on_children_change(self)
