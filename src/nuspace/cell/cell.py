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

from operator import itemgetter
from typing import TYPE_CHECKING, Any

import nu
import nustd.kv as kv
from nu.lang import Form, Null, Surface, is_null
from nuspace.lang.path import UP, parse_path
from nuspace.lang.selector import parse_selector
from nuspace.store import ROOT, Space

from .find import Find, matches
from .walk import follow, known, look_up, path_to, upwards


if TYPE_CHECKING:
    from collections.abc import Callable


__all__ = ["Cell"]


def _from_root(path: str | Null) -> str | Null:
    """``path``, refused when it does not start at the root."""
    if not is_null(path) and not parse_path(path).absolute:
        msg = f"path {path!r} has no start: use .at({path!r}) on the cell it starts from"
        raise ValueError(msg)
    return path


_FromRoot = nu.host(_from_root, name="FromRoot")


def _check(text: nu.StrArg, check: Callable[[str], object]) -> None:
    """Run ``check`` now on text that is known now. A term is checked when it runs."""
    if isinstance(text, str):
        check(text)


class Cell(Surface, Form[str]):
    """One cell, or none. Yields its id, or NULL.

    Make one with :meth:`from_path` or :meth:`from_id`, or from another with
    :meth:`at` and :meth:`parent`. ``Cell(id)`` works too but trusts its id:
    it takes any for a cell that is there, where ``from_id`` looks. Use it on
    ids the space just gave out, as a stream does.

    What a cell has is a property: ``id``, ``name``, ``cls``, ``attributes``,
    and of its content ``spec``, ``version``, ``args``.
    What has to be looked for is a method: ``path()``, ``parent()``,
    ``children()``, ``select(...)``.

    **When there is no cell**, ``exists()`` is false, ``parent`` leads to
    none and so does ``at``, unless its path starts with ``/``. Properties and
    ``path()`` read NULL, streams are empty and nothing matches.
    ``.fallback(...)`` is safe on a NULL, other methods of the value are not:
    ``cell.cls.contains("web")`` raises, so write ``cell.matches(".web")``, or
    check ``exists()`` first. A path, selector or id that reads NULL itself is
    like a cell that is not there. A change or a watch raises
    :class:`~nuspace.errors.Missing`, saying where it looked.

    **Streams** yield ids. ``Cell(id)`` makes a cell of one:
    ``cell.children().map(lambda id: Cell(id).name)``. A stream reads as it is
    pulled and keeps one snapshot open until it is drained, so all of it is
    one state of the space:

    - on its own, a loop over it may change the space. It goes on yielding what
      was there when it started.
    - inside an ``atomic`` it reads what that ``atomic`` writes. Take
      ``.to_list()`` first and change after.
    - don't wait in a loop over it: the snapshot stays open meanwhile.

    **Watches** are ``on_change``, ``on_entry_change`` and
    ``on_children_change``. Each opens a subscription for a reactive flow such
    as ``nu.ReactEvery``, or ``nu.Reconcile``, which also looks once at the
    start::

        nu.ReactEvery(Cell.from_path("/team").on_children_change(), lambda child: ...)

    A notice says "look again" and hands on an id. It is no record: one change
    may give several, and a rare one is lost.

    The cell is looked up once, when the subscription opens. From then on it is
    about that cell, by id: it goes along when the cell is renamed, moved or
    detached. When a path leads to another cell later, the subscription does
    not follow. A flow that cares about the path has to open it again.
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
        """The cell with this id, attached or not. None when the space has no such id."""
        return cls(kv.atomic(look_up(id)))

    def at(self, path: nu.StrArg) -> Cell:
        """The cell ``path`` leads to from this one. One that starts with ``/`` starts at the root.

        Raises:
            ValueError: Not a path. At build when the text is known then.
        """
        _check(path, parse_path)
        return Cell(kv.atomic(follow(path, self)))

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

    @property
    def spec(self) -> nu.Str:
        """The id of the Spec it holds. NULL while it has no content, as the next two."""
        return nu.Str(kv.atomic(Space.content[self._key].spec))

    @property
    def version(self) -> nu.Str:
        """The version of the Spec, as it was given."""
        return nu.Str(kv.atomic(Space.content[self._key].version))

    @property
    def args(self) -> nu.Str:
        """The args for the Spec: Python source that sets ``args``. ``""`` when there are none."""
        return nu.Str(kv.atomic(Space.content[self._key].args))

    def path(self) -> nu.Str:
        """The path that leads to it from the root. NULL when none does: the cell is detached."""
        return nu.Str(kv.atomic(path_to(self)))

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
            return Cell(me).parent().children().filter(lambda id: id != me)

        return nu.Iterator(kv.atomic(nu.let(body, me=self._key)))

    def ancestors(self) -> nu.Iterator:
        """The ids above it: its parent first, the top last."""
        return nu.Iterator(kv.atomic(upwards(self)[1:].iter()))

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
        return nu.Bool(kv.atomic(matches(self, selector)))

    # --- watching ---
    # A stored key is ("/", "nodes", id, "cls"), or ("/", ..., id) for the other two.

    def on_change(self) -> nu.Nu[Any]:
        """Told when its name, class or attributes change. Hands on its id."""
        return kv.atomic(Space.nodes[known(self)].on_change(emit=itemgetter(2)))

    def on_entry_change(self) -> nu.Nu[Any]:
        """Told when it is attached, moved, reordered or detached. Hands on its id.

        What happens to its siblings or its ancestors says nothing here.
        """
        return kv.atomic(Space.indexes.parents[known(self)].on_change(emit=itemgetter(-1)))

    def on_children_change(self) -> nu.Nu[Any]:
        """Told when a child is attached, moved, reordered or detached. Hands on the child's id.

        What a child has, its name too, says nothing here.
        """
        children = Space.entries[known(self)].children
        return kv.atomic(children.on_children_change(emit=itemgetter(-1)))
