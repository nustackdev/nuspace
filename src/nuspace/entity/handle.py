"""The bound handle: a kind's store verbs with one node bound, what ``cell.entity(Kind)`` gives.

``Cell.from_path("/notes").entity(Film)`` binds the cell's node, so a key is
all an item needs: ``.get(key)``, ``.keys()``, ``.items()``,
``.address(key)``, and on an :class:`~.kinds.Entity` ``.add(item)``,
``.update(key, item)``, ``.remove(key)``. Each is the kind's own verb with
the node filled in: plain nu terms the caller brackets. The node is the
cell's ``.id``, resolved again by every term that reads it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Generic, TypeVar, cast

from nu.lang.sentinels import UNSET, Unset

from .store import entries


if TYPE_CHECKING:
    import nu
    import nustd.kv

    from .kinds import BaseEntity


__all__ = ["EntityHandle"]


E = TypeVar("E", bound="BaseEntity")


class EntityHandle(Generic[E]):
    """One kind's items at one node, by key.

    Args:
        kind: The kind.
        node: The node's id, any ``StrArg``.
    """

    __slots__ = ("_kind", "_node")

    def __init__(self, kind: type[E], node: nu.StrArg) -> None:
        self._kind = kind
        self._node = node

    @property
    def kind(self) -> type[E]:
        """The kind bound."""
        return self._kind

    def address(self, key: nu.StrArg) -> nu.Dict:
        """The item's address, ``{kind, node, key}``."""
        return self._kind.address(self._node, key)

    def get(self, key: nu.StrArg) -> E:
        """The item at ``key``, typed as the kind: ``.get("a").title`` is a ref. Reads nothing."""
        return cast("E", entries(self._kind, self._node)[key])

    def keys(self) -> nu.List:
        """The keys of the node's items, ``[]`` when it holds none. A read."""
        return self._kind.keys(self._node)

    def items(self) -> nu.List:
        """The node's items as ``(key, item)`` pairs, each item plain data. A read."""
        return self._kind.items(self._node)

    def add(
        self,
        item: object,
        *,
        key: nu.StrArg | Unset = UNSET,
        into: nustd.kv.ObjectRef | nu.ObjectRef | Unset = UNSET,
    ) -> nu.Nu:
        """``item`` added, under ``key`` or a minted one, ``into`` set to its address. See ``Entity.add``."""
        return self._kind.add(self._node, item, key=key, into=into)  # type: ignore[attr-defined]

    def update(self, key: nu.StrArg, item: object) -> nu.Nu:
        """The item at ``key`` replaced whole. See ``Entity.update``."""
        return self._kind.update(self.address(key), item)  # type: ignore[attr-defined]

    def remove(self, key: nu.StrArg) -> nu.Nu:
        """The item at ``key`` erased. See ``Entity.remove``."""
        return self._kind.remove(self.address(key))  # type: ignore[attr-defined]

    def __reduce__(self) -> tuple[Any, ...]:
        return (type(self), (self._kind, self._node))

    def __repr__(self) -> str:
        return f"<{self._kind.__name__} items at {self._node!r}>"
