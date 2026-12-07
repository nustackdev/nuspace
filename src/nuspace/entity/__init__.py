"""``nuspace.entity``: root entities, their kinds, where they sit and finding them.

An entity is an item of a kind kept in a cell's collection, under
``State.entities[kind][node][key]``. What makes a kind: a subclass of
:class:`Entity` with a full name, and an ``EntitySpec`` registering it. Its
verbs are plain classmethods, checked by the consumer that needs one
(:mod:`.protocols`).

- :mod:`.base`: :class:`Entity`, :func:`kind_name`.
- :mod:`.protocols`: :class:`SupportsMatch`, :class:`SupportsRender`,
  :class:`SupportsForm`, :class:`SupportsRepr`.
- :mod:`.refs`: :func:`collection`, one node's items of a kind, the one
  spelling of the ``State.entities`` chain.
- :mod:`.search`: :func:`search`, a full scan of one kind.

Programs reach a collection through a cell: ``cell.collection(File)``,
``cell.entity(File, key)``. Writes always name a node.

Workers import this package: nothing here may pull in a server.
"""

from .base import Entity, kind_name
from .protocols import SupportsForm, SupportsMatch, SupportsRender, SupportsRepr
from .refs import collection
from .search import search


__all__ = [
    "Entity",
    "SupportsForm",
    "SupportsMatch",
    "SupportsRender",
    "SupportsRepr",
    "collection",
    "kind_name",
    "search",
]
