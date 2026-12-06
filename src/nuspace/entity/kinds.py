"""Entity kinds: a Shape that is indexed, and the verbs over its items.

An entity kind is a Shape, its slots declared on the class, any slot type,
named in full with the ``name`` class keyword::

    class Film(nuspace.Entity, name="films.Film"):
        title = nustd.kv.StrRef.slot()
        year = nustd.kv.IntRef.slot()

The kind's items are its root values, kept per node in State, kind first
(:mod:`.store`). An embedded entity (a slot holding another kind's Shape) is
a plain copy, never indexed; the item verbs work on it all the same.

Two roots, like ``BaseException`` and ``Exception``:

- :class:`BaseEntity`, the bare indexed kind: the store verbs that read
  (``get``, ``keys``, ``items``, ``address``) and two written item verbs,
  ``render`` and ``repr``.
- :class:`Entity`, CRUD and search on top: ``add``, ``update``,
  ``remove``, all through one ``_write``; ``search``; and the written item
  verbs ``match``, ``search_fields``, ``render_form``, plus ``render_hit``,
  which defaults to ``repr`` cut in a Text.

Every verb is a classmethod: a kind is never instantiated. The store verbs
take an address, ``{kind, node, key}`` (:func:`~.store.address`), and build
plain nu terms the caller brackets (``nuspace.atomic``), as ``.state()``
does: they are no ops. A written item verb a kind leaves out is refused when
its :class:`~nuspace.specs.EntitySpec` is made; a slot named after a verb is
refused when the class is.

Workers import this module: nothing here may pull in a server.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, ClassVar, TypeVar, cast

import nu
import nustd.kv
import nustd.ui
from nu.domains.shape import ShapeMeta
from nu.lang import NULL
from nu.lang.sentinels import UNSET, Unset
from nuspace.errors import Exists, Missing, Refused
from nuspace.utils import MintId, Typed, keys_of
from nuspace.utils.checks import refuse

from .store import address, entries, held, holders


__all__ = [
    "HIT_WIDTH",
    "INPUTS",
    "NUMBER_INPUT",
    "SWITCH_INPUT",
    "TEXT_INPUT",
    "BaseEntity",
    "Entity",
    "EntityMeta",
    "SearchField",
    "matched",
]


E = TypeVar("E", bound="BaseEntity")


#: A search field's inputs: a text box, a number input, a switch.
TEXT_INPUT = "text"
NUMBER_INPUT = "number"
SWITCH_INPUT = "switch"
INPUTS = (TEXT_INPUT, NUMBER_INPUT, SWITCH_INPUT)

#: How many characters of ``repr`` the default ``render_hit`` shows.
HIT_WIDTH = 80

#: The prefix of a key ``add`` mints.
KEY_PREFIX = "e"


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


class EntityMeta(ShapeMeta):
    """A Shape's metaclass that refuses a slot named after a verb of the kind.

    A slot is a class attribute, so one named ``render`` would replace the
    verb. Every slot is checked, inherited ones included, once the Shape has
    collected them all.
    """

    def __new__(
        mcs,
        cls_name: str,
        bases: tuple[type, ...],
        namespace: dict[str, object],
        /,
        **kwargs: object,
    ) -> type:
        """Build the Shape, then refuse a slot named after one of its verbs."""
        cls = super().__new__(mcs, cls_name, bases, namespace, **kwargs)
        clash = sorted(set(cls._slots) & cls._verbs)  # type: ignore[attr-defined]
        if clash:
            msg = (
                f"Entity {cls_name}: slot {clash[0]!r} is the name of a verb. "
                f"Rename the slot (e.g. {clash[0] + '_'!r})"
            )
            raise TypeError(msg)
        return cls


def _not_written(cls: type, verb: str) -> nu.Nu:
    msg = f"{cls.__qualname__} writes no {verb}"
    raise NotImplementedError(msg)


class BaseEntity(nu.Shape, metaclass=EntityMeta):
    """The bare indexed kind: its items read by address, drawn and said in one line.

    Subclass it with a full name, ``class Film(BaseEntity, name="films.Film")``,
    for a kind nobody adds to or searches by hand; :class:`Entity` for one
    that is. The name is ``<package>.<Name>``: the kind's identity in the
    store, read off the class alone, so naming a kind loads nothing. The
    package is the one whose extension registers it.

    Attributes:
        __kind__: The full name, as declared: ``nuverse.Text``.

    Raises:
        TypeError: A subclass declares no name.
        ValueError: The name is not ``<package>.<Name>``.
    """

    __kind__: ClassVar[str] = ""

    #: The verbs no slot may be named after.
    _verbs: ClassVar[frozenset[str]] = frozenset(
        {"address", "get", "keys", "items", "render", "repr"}
    )

    #: The item verbs every kind writes, checked by its EntitySpec.
    _written: ClassVar[tuple[str, ...]] = ("render", "repr")

    def __init_subclass__(
        cls, name: str | None = None, _root: bool = False, **kwargs: object
    ) -> None:
        super().__init_subclass__(**kwargs)
        if _root:
            return
        if name is None:
            msg = f"{cls.__qualname__} declares no name: class {cls.__name__}(Entity, name=...)"
            raise TypeError(msg)
        package, dot, word = name.partition(".")
        if not (package and dot and word) or "." in word:
            msg = f"{cls.__qualname__}: a kind's name is <package>.<Name>, not {name!r}"
            raise ValueError(msg)
        cls.__kind__ = name

    @classmethod
    def _missing_verbs(cls) -> tuple[str, ...]:
        """The item verbs the kind must write and leaves as its root's."""
        roots = [root for root in (Entity, BaseEntity) if issubclass(cls, root)]
        root = roots[0]

        def own(verb: str) -> bool:
            return getattr(cls, verb).__func__ is not getattr(root, verb).__func__

        return tuple(verb for verb in root._written if not own(verb))

    # --- Store verbs: reads -------------------------------------------------------

    @classmethod
    def address(cls, node: nu.StrArg, key: nu.StrArg) -> nu.Dict:
        """An item's address, ``{"kind": name, "node": node, "key": key}``, plain data."""
        return address(cls, node, key)

    @classmethod
    def get(cls: type[E], addr: Mapping[str, Any] | nu.Nu) -> E:
        """The item at ``addr``, typed as the kind: ``Film.get(addr).title`` is a ref.

        Reads nothing: ``.extract()`` gives the whole item, a slot reads
        NULL where the item or the slot was never written. The address's
        ``kind`` is not read: the kind is this class.
        """
        at = nu.Dict(addr)
        return cast("E", entries(cls, at["node"])[at["key"]])

    @classmethod
    def keys(cls, node: nu.StrArg) -> nu.List:
        """The keys of the kind's items at ``node``, ``[]`` when it holds none. A read."""
        return keys_of(held(cls, node))

    @classmethod
    def items(cls, node: nu.StrArg) -> nu.List:
        """The kind's items at ``node`` as ``(key, item)`` pairs, each item plain data. A read."""

        def pairs(at: nu.ObjectRef) -> nu.Nu:
            mapping = held(cls, nu.Str(at))

            def pair(key: nu.Nu) -> nu.Nu:
                return nu.Tuple.of(key, mapping[nu.Str(key)].extract())

            return keys_of(mapping).iter().map(pair).to_list()

        return nu.List(nu.let(pairs, at=node))

    # --- Item verbs, written per kind ---------------------------------------------

    @classmethod
    def render(cls, item: Any) -> nu.Nu:  # noqa: ANN401
        """``item`` drawn in full, as bare ui chains. Written per kind."""
        return _not_written(cls, "render")

    @classmethod
    def repr(cls, item: Any) -> nu.Str:  # noqa: ANN401
        """``item`` as one plain line, for agents, the CLI, logs and search. Written per kind."""
        return _not_written(cls, "repr")


class Entity(BaseEntity, _root=True):
    """An indexed kind people and programs add to, change, remove and search.

    Adds to :class:`BaseEntity` the writing store verbs (``add``,
    ``update``, ``remove``, each through :meth:`_write`), :meth:`search`
    across the space, and the item verbs a search needs: :meth:`match`,
    :meth:`search_fields`, :meth:`render_form`, written per kind, and
    :meth:`render_hit`, ``repr`` cut in a Text unless the kind draws its own.
    """

    _verbs: ClassVar[frozenset[str]] = BaseEntity._verbs | {
        "add",
        "update",
        "remove",
        "search",
        "match",
        "search_fields",
        "render_form",
        "render_hit",
    }
    _written: ClassVar[tuple[str, ...]] = (
        *BaseEntity._written,
        "match",
        "search_fields",
        "render_form",
    )

    # --- Store verbs: writes ------------------------------------------------------

    @classmethod
    def _write(cls, addr: nu.Nu, item: object) -> nu.Nu:
        """The one write: ``item`` stored whole at ``addr``, or the item erased when ``UNSET``.

        Refuses an address of another kind. ``item`` is a mapping of the
        kind's slots, a plain one or a term; a plain one naming a key that
        is no slot is refused at build.

        Raises:
            TypeError: ``item`` names a key that is no slot of the kind, at build.
            Refused: ``addr`` is another kind's.
        """
        if isinstance(item, Mapping):
            unknown = sorted(set(item) - set(cls._slots))
            if unknown:
                msg = f"{cls.__qualname__}: {unknown} are no slots of the kind"
                raise TypeError(msg)
        at = nu.Dict(addr)
        ref = held(cls, at["node"])[at["key"]]
        wrong = nu.Str(at["kind"]) != cls.__kind__
        write = ref.erase() if item is UNSET else ref.set(item)
        return (
            refuse(wrong, Refused, "an address of ", at["kind"], " given to ", cls.__kind__)
            >> write
        )

    @classmethod
    def add(
        cls,
        node: nu.StrArg,
        item: object,
        *,
        key: nu.StrArg | Unset = UNSET,
        into: nustd.kv.ObjectRef | nu.ObjectRef | Unset = UNSET,
    ) -> nu.Nu:
        """``item`` added at ``node``, under ``key``, a fresh minted one unless given.

        Args:
            node: The id of the node to hold it.
            item: The item, a mapping of the kind's slots.
            key: Its key. Minted with ``MintId`` unless given.
            into: A ref set to the new item's address.

        Raises:
            Exists: ``key`` is taken at ``node``.
        """

        def body(at: nu.ObjectRef, k: nu.ObjectRef) -> nu.Nu:
            node_, key_ = nu.Str(at), nu.Str(k)
            taken = refuse(
                held(cls, node_)[key_].exists(),
                Exists,
                cls.__kind__,
                " ",
                key_,
                " is taken at ",
                node_,
            )
            addr = address(cls, node_, key_)
            steps = taken >> cls._write(addr, item)
            return steps if into is UNSET else steps >> into.set(addr)

        return nu.let(body, at=node, k=MintId(KEY_PREFIX) if key is UNSET else key)

    @classmethod
    def update(cls, addr: Mapping[str, Any] | nu.Nu, item: object) -> nu.Nu:
        """The item at ``addr`` replaced whole by ``item``.

        Raises:
            Missing: No item at ``addr``.
        """
        return nu.let(lambda a: cls._there(a) >> cls._write(a, item), a=addr)

    @classmethod
    def remove(cls, addr: Mapping[str, Any] | nu.Nu) -> nu.Nu:
        """The item at ``addr`` erased.

        Raises:
            Missing: No item at ``addr``.
        """
        return nu.let(lambda a: cls._there(a) >> cls._write(a, UNSET), a=addr)

    @classmethod
    def _there(cls, addr: nu.Nu) -> nu.Nu:
        """Refuse an address no item sits at."""
        at = nu.Dict(addr)
        missing = held(cls, at["node"])[at["key"]].exists().not_()
        return refuse(missing, Missing, "no ", cls.__kind__, " ", at["key"], " at ", at["node"])

    # --- Search -------------------------------------------------------------------

    @classmethod
    def search(cls, **question: Any) -> nu.List:  # noqa: ANN401
        """Every item of the kind :meth:`match` holds for, at every live node. A bare read.

        Walks the kind's holders (:func:`~.store.holders`), a removed node
        skipped, node by node in id order (ids are slugs: the order means
        nothing). The keywords are :meth:`match`'s; one left out stays
        ``UNSET``. It reads Space too (whether a node is live), so its
        caller brackets it with ``nuspace.atomic``.

        Yields:
            A list of ``(address, repr)`` pairs: the item's address and its
            :meth:`repr`. The whole item is ``get(address).extract()``.
        """
        from nuspace.cell import Cell  # the cell reaches entities through this module
        from nuspace.ops.node import exists

        def at_node(node: nu.Str) -> nu.Nu:
            mapping = held(cls, node)

            def pair(found: nu.Nu) -> nu.Nu:
                key = nu.Str(found)
                return nu.Tuple.of(address(cls, node, key), cls.repr(Typed(mapping[key], cls)))

            return matched(cls, node, question).map(pair).to_list()

        live = holders(cls).iter().filter(lambda at: exists(Cell.from_id(at)))
        return nu.List(live.map(lambda at: at_node(nu.Str(at))).flatten().to_list())

    # --- Item verbs ---------------------------------------------------------------

    @classmethod
    def match(cls, item: Any, **question: Any) -> nu.Bool:  # noqa: ANN401
        """Whether ``item`` answers the question. Written per kind, with keyword-only arguments.

        Each keyword is one part of the question, defaulting to ``UNSET``,
        so ``match`` branches on it at construction and the term holds only
        the checks asked for. Asked nothing, it says which items the kind
        lists at all.
        """
        return _not_written(cls, "match")

    @classmethod
    def search_fields(cls) -> list[SearchField]:
        """The search form, one :class:`SearchField` per ``match`` keyword it asks. Written per kind."""
        return _not_written(cls, "search_fields")

    @classmethod
    def render_form(cls, item: Any = NULL) -> nu.Nu:  # noqa: ANN401
        """A form editing ``item``, or a new one when NULL, as bare ui chains. Written per kind."""
        return _not_written(cls, "render_form")

    @classmethod
    def render_hit(cls, item: Any) -> nu.Nu:  # noqa: ANN401
        """``item`` as one search hit: :meth:`repr` on one line, its first :data:`HIT_WIDTH` characters.

        An ellipsis where cut, set on a ``nustd.ui.TextRef("hit")``. A kind
        drawing its hits otherwise overrides it.
        """
        line = nu.Str(cls.repr(item)).replace("\n", " ").strip()
        cut = line[:HIT_WIDTH] + nu.If(line.len() > HIT_WIDTH, "…", "")
        return nustd.ui.TextRef("hit").set(cut)


def matched(kind: type[Entity], node: nu.StrArg, question: Mapping[str, Any]) -> nu.Iterator:
    """The keys of the items at ``node`` that ``kind``'s :meth:`~Entity.match` holds for. A bare read.

    One node's share of :meth:`Entity.search`, for a reader walking the
    holders itself, a snapshot per node.

    Args:
        kind: The kind.
        node: The id of the node holding them.
        question: ``match``'s keywords.
    """
    items = entries(kind, node)
    return (
        keys_of(held(kind, node))
        .iter()
        .filter(lambda found: kind.match(items[nu.Str(found)], **question))
    )
