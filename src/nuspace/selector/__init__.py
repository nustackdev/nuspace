"""Selectors: transforms applied to a node's prog by what the node is, where the prog loads.

Assembly configuration, not space data: classes live on nodes, the selector
map lives with the assembly and reaches every process a prog loads in. The
kernel's ``load`` asks it for the transforms matching a node and hands them
to ``MNu.transform``; nu does the rest.

- :mod:`.parse`: selector syntax, one class or every node for now (:func:`class_of`).
- :mod:`.selectors`: entries, the map in ``load``'s order (:func:`ordered`),
  asked by :func:`selected`.
- :mod:`.fabric`: the map bound once per process (:class:`Selectors`),
  read from any term there (:class:`SelectorsRef`).
"""

from .fabric import Selectors, SelectorsRef, bound
from .parse import EVERY, class_of
from .selectors import Entry, ordered, selected


__all__ = [
    "EVERY",
    "Entry",
    "Selectors",
    "SelectorsRef",
    "bound",
    "class_of",
    "ordered",
    "selected",
]
