"""Content kinds: an item's Shape, how it is matched, how it draws, and finding items of a kind.

Content is the part of State with a kind (:mod:`nuspace.shapes.state`). A
kind declares the Shape of its items and behaviors over one item: ``match``
(a search's question), ``render`` and ``render_hit`` (how it draws). Adding,
reading, listing and removing items are plain nu on the refs a cell builds
(``Cell.from_path("/notes").entity(TextContent)["title"]``), so a kind has no
accessors of its own. :func:`entries` is the one spelling of where a kind's
items sit at a node, which cells and the finding below build on.

Items sit per node, any node: a cell, a plane, or the root plane (the
space's own). Finding reads one kind's subtree, node by node, all bare
reads: :func:`holders` lists the nodes holding its items, :func:`matched`
the items ``match`` holds for at one node, :meth:`Content.find` both
together. A search reads per kind, so it never touches another kind's
items; the web device's search drives it a node at a time
(``nuverse.system_planes.search``).

Workers import this module: nothing here may pull in a server.
"""

from __future__ import annotations

import inspect
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, ClassVar, Generic, TypeVar, cast, get_args, get_origin

import nu
from nu.lang.sentinels import UNSET, Unset
from nuspace.specs.registry import content_spec, kind_name
from nuspace.utils import TypedItems, keys_of

from .state import State


if TYPE_CHECKING:
    from collections.abc import Mapping


__all__ = [
    "INPUTS",
    "NUMBER_INPUT",
    "SWITCH_INPUT",
    "TEXT_INPUT",
    "UNSET",
    "Content",
    "SearchField",
    "Unset",
    "address",
    "entries",
    "holders",
    "kind_name",
    "matched",
]


S = TypeVar("S", bound=nu.Shape)


#: A search field's inputs: a text box, a number input, a switch.
TEXT_INPUT = "text"
NUMBER_INPUT = "number"
SWITCH_INPUT = "switch"
INPUTS = (TEXT_INPUT, NUMBER_INPUT, SWITCH_INPUT)

#: A ``match`` keyword's annotation, read as words, to the input it gets. First hit wins.
_ANNOTATED = (
    (re.compile(r"\b(BoolArg|bool|Bool)\b"), SWITCH_INPUT),
    (re.compile(r"\b(FloatArg|float|Float|IntArg|int|Int)\b"), NUMBER_INPUT),
)


@dataclass(frozen=True)
class SearchField:
    """One field of a kind's search form: the ``match`` keyword it fills and how it is asked.

    Args:
        name: The keyword.
        input: :data:`TEXT_INPUT`, :data:`NUMBER_INPUT` or :data:`SWITCH_INPUT`.
        label: What the form shows beside it.
    """

    name: str
    input: str = TEXT_INPUT
    label: str = ""


def _input(annotation: object) -> str:
    """The input a ``match`` keyword annotated so gets: a switch, a number, or text."""
    if annotation is inspect.Parameter.empty:
        return TEXT_INPUT
    spelled = annotation if isinstance(annotation, str) else getattr(annotation, "__name__", "")
    spelled = spelled or str(annotation)
    for words, given in _ANNOTATED:
        if words.search(spelled):
            return given
    return TEXT_INPUT


def _label(name: str) -> str:
    """A keyword as a form says it: ``min_loss`` as ``Min loss``."""
    return name.replace("_", " ").strip().capitalize()


def _name(kind: str | type[Content[Any]]) -> str:
    """A kind's registered name, ``<package>.<name>``, or the name given as is."""
    return kind if isinstance(kind, str) else kind_name(kind)


def _schema(kind: str | type[Content[Any]]) -> type[nu.Shape]:
    """A kind's item Shape, the kind found by its registered name when given one."""
    found = content_spec(kind).kind if isinstance(kind, str) else kind
    return found.schema()


def entries(
    kind: str | type[Content[Any]],
    node: nu.StrArg,
    *,
    schema: type[nu.Shape] | None = None,
) -> TypedItems:
    """One node's items of a kind, by content key, each typed as the kind's Shape.

    ``[key].body`` is ``Note.body.with_parent(...entries[key])``, the kind's
    slot placed under the item. The mapping is the store's own: ``keys()`` lists
    the node's items, ``[key].erase()`` removes one, and a write to a new key
    adds it. A node no item ever landed at has no mapping yet: ``exists()``
    is False, and ``keys`` or ``len`` raise. Builds a ref, reads nothing.

    The path: ``State.entities_by_kind[kind].nodes[node].entries``.

    Args:
        kind: The kind, or its registered name (``nuverse.Text``).
        node: The node's id, any ``StrArg``: a cell, a plane, or the root
            plane (the space's own items).
        schema: The item Shape, when ``kind`` is a name with no installed
            kind behind it. Defaults to the kind's own.

    Raises:
        LookupError: ``kind`` is not installed and no ``schema`` is given.
    """
    held = State.entities_by_kind[_name(kind)].nodes[node].entries
    # Each item is the empty Entry: the kind's Shape sits on it through with_parent.
    return TypedItems(held, schema if schema is not None else _schema(kind))


def address(kind: str | type[Content[Any]], node: nu.StrArg, key: nu.StrArg) -> nu.Dict:
    """An item's address as plain data: ``{"kind": name, "node": id, "key": key}``.

    What a search hit, :meth:`Content.find` and a cell linking to an item
    keep. Read it back with :func:`entries`.

    Args:
        kind: The kind, or its registered name.
        node: The id of the node holding it.
        key: The item's content key at that node.
    """
    return nu.Dict.of(kind=_name(kind), node=node, key=key)


class Content(Generic[S]):
    """A kind: the behaviors of one kind of item and the Shape they read. Not a Shape.

    Subclass it over the item Shape,
    ``class TextContent(Content[Text], name="nuverse.Text")``, and register it in an
    extension with a ``ContentSpec``, which says how a space presents it.
    Every behavior is a classmethod; a kind is never instantiated.

    Behaviors:

    - :meth:`match`, the question, as keyword arguments. The item's own
      logic: it works anywhere. A keyword left out stays ``UNSET``, so
      ``match`` branches on it at construction and the term it builds holds
      only the checks asked for.
    - :meth:`render`, :meth:`render_hit`: how an item draws in full and as a
      search hit. Bare ui chains, landed under wherever the drawing goes
      (the search plane's hits, ``nuverse.system_planes.search``).
    - :meth:`form`: the search form, generated from ``match``'s keywords.
    - :meth:`find`: every item ``match`` holds for, at every node.

    Every kind names itself in full, ``<package>.<Name>``: its identity in
    the store, read off the class alone, so naming a kind loads nothing. The
    package is the one whose extension registers it; the name is by
    convention the class name less ``Content``.

    Attributes:
        name: The full name, as declared: ``nuverse.Text``.

    Raises:
        TypeError: A subclass declares no name.
        ValueError: The name is not ``<package>.<Name>``.
    """

    name: ClassVar[str] = ""

    def __init_subclass__(cls, name: str | None = None, **kwargs: object) -> None:
        super().__init_subclass__(**kwargs)
        if name is None:
            msg = (
                f"{cls.__qualname__} declares no name: class {cls.__name__}(Content[...], name=...)"
            )
            raise TypeError(msg)
        package, dot, word = name.partition(".")
        if not (package and dot and word) or "." in word:
            msg = f"{cls.__qualname__}: a kind's name is <package>.<Name>, not {name!r}"
            raise ValueError(msg)
        cls.name = name

    @classmethod
    def schema(cls) -> type[S]:
        """The kind's Shape: the argument ``Content[...]`` was given, here or in a base.

        Raises:
            TypeError: The class names none, eg a generic base kind.
        """
        for klass in cls.__mro__:
            for base in getattr(klass, "__orig_bases__", ()):
                origin = get_origin(base)
                if isinstance(origin, type) and issubclass(origin, Content):
                    (arg,) = get_args(base)
                    if isinstance(arg, type) and issubclass(arg, nu.Shape):
                        return cast("type[S]", arg)
        msg = f"{cls.__qualname__} names no schema: subclass Content[YourShape]"
        raise TypeError(msg)

    # --- Behaviors ---------------------------------------------------------------

    @classmethod
    def match(cls, item: S) -> nu.Bool:
        """Whether ``item`` answers the question. Override it, adding keyword-only arguments.

        Each keyword is one part of the question, defaulting to ``UNSET``,
        and is a field of the search form (:meth:`form`). The default asks
        nothing, so every item of the kind matches: a kind with no question
        lists all its items.
        """
        return nu.Bool(True)

    @classmethod
    def render(cls, item: S) -> nu.Nu:
        """``item`` drawn in full, as bare ui chains. Draws nothing by default."""
        return nu.Noop()

    @classmethod
    def render_hit(cls, item: S) -> nu.Nu:
        """``item`` drawn as one search hit, as bare ui chains. Draws nothing by default."""
        return nu.Noop()

    @classmethod
    def form(cls) -> tuple[SearchField, ...]:
        """The search form: one field per keyword of :meth:`match`, in order.

        A keyword annotated with ``BoolArg`` (or ``bool``) is a switch, one
        with ``FloatArg`` or ``IntArg`` (or ``float``, ``int``) a number
        input, any other a text box. Override it to ask otherwise; each
        field's ``name`` is the keyword it fills.
        """
        params = list(inspect.signature(cls.match).parameters.values())[1:]
        named = (inspect.Parameter.KEYWORD_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
        return tuple(
            SearchField(p.name, _input(p.annotation), _label(p.name))
            for p in params
            if p.kind in named
        )

    @classmethod
    def find(cls, **question: Any) -> nu.Nu:  # noqa: ANN401
        """Every item of the kind :meth:`match` holds for, at every node. A bare read.

        Node by node, in id order (ids are slugs: the order means nothing),
        as a search walks them. The keywords
        are :meth:`match`'s; one left out stays ``UNSET``, so asked nothing,
        every item ``match`` lets through is found. Its caller brackets it,
        eg ``nuspace.atomic(...)``.

        Yields:
            A list of ``(address, item)`` pairs: the item's :func:`address`
            and its fields, plain data.
        """
        name = kind_name(cls)

        def node_pairs(node: nu.StrArg) -> nu.Nu:
            held = entries(cls, node)

            def pair(found: nu.Nu) -> nu.Nu:
                key = nu.Str(found)
                return nu.Tuple.of(address(name, node, key), held[key].extract())

            return matched(cls, node, question).map(pair).to_list()

        each = holders(cls).iter().map(lambda at: node_pairs(nu.Str(at)))
        return each.flatten().to_list()


# --- Finding -----------------------------------------------------------------------


def holders(kind: type[Content[Any]]) -> nu.List:
    """The ids of the nodes holding items of ``kind``, in id order (no meaning: ids are slugs). A bare read, one kind's index."""
    return keys_of(State.entities_by_kind[kind_name(kind)].nodes)


def matched(kind: type[Content[Any]], node: nu.StrArg, question: Mapping[str, Any]) -> nu.Iterator:
    """The keys of the items at ``node`` that ``kind``'s :meth:`~Content.match` holds for. A bare read.

    Args:
        kind: The kind.
        node: The id of the node holding them.
        question: ``match``'s keywords.
    """
    held = entries(kind, node)
    return keys_of(held).iter().filter(lambda found: kind.match(held[nu.Str(found)], **question))
