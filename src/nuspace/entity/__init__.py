"""``nuspace.entity``: entity kinds, Shapes that are indexed and carry verbs.

- :mod:`.kinds`: :class:`BaseEntity` (the bare indexed kind) and
  :class:`Entity` (CRUD and search on top), their store and item verbs, and
  :class:`SearchField`, what ``search_fields`` returns.
- :mod:`.store`: where a kind's items sit, :func:`entries`, :func:`address`,
  :func:`holders`.
- :mod:`.handle`: :class:`EntityHandle`, the verbs with a node bound, what
  ``cell.entity(Kind)`` gives.

A kind registers in an extension with an :class:`~nuspace.specs.EntitySpec`
(``Extension(entities=...)``). ``nuspace.BaseEntity``, ``nuspace.Entity``
and ``nuspace.EntitySpec`` are the top level's.

Workers import this package: nothing here may pull in a server.
"""

from .handle import EntityHandle
from .kinds import (
    HIT_WIDTH,
    INPUTS,
    NUMBER_INPUT,
    SWITCH_INPUT,
    TEXT_INPUT,
    BaseEntity,
    Entity,
    EntityMeta,
    SearchField,
    matched,
)
from .store import address, entries, holders, kind_of


__all__ = [
    "HIT_WIDTH",
    "INPUTS",
    "NUMBER_INPUT",
    "SWITCH_INPUT",
    "TEXT_INPUT",
    "BaseEntity",
    "Entity",
    "EntityHandle",
    "EntityMeta",
    "SearchField",
    "address",
    "entries",
    "holders",
    "kind_of",
    "matched",
]
