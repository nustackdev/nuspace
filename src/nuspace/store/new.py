"""What a new cell or run starts with: an id nobody has, and for a cell its empty records."""

from __future__ import annotations

import nu
from nuspace.errors import Exists
from nuspace.lang.name import generated_name

from .space import Space


__all__ = ["new_id", "new_node", "new_run_id"]


#: Tries at a free id before giving up. More than one is rare already.
_TRIES = 5


def _free_id(rows: nu.Ref) -> nu.Nu:
    """An id that is no key of ``rows``."""
    return nu.StepUntil(
        generated_name(),
        lambda _: generated_name(),
        lambda id: rows.contains(id).not_(),
        limit=_TRIES,
        exc_cls=Exists,
        msg="no free id found",
    )


def new_id() -> nu.Nu:
    """An id that no cell has.

    Raises:
        Exists: None was found.
    """
    return _free_id(Space.nodes)


def new_run_id() -> nu.Nu:
    """An id that no run has.

    Raises:
        Exists: None was found.
    """
    return _free_id(Space.runs)


def new_node(id: nu.StrArg) -> nu.Nu:
    """Write an empty node, with its empty children and names, so all can be read and watched.

    Slot by slot: a record set as one dict stores what is inside it as plain
    dicts and lists, not the way its slots declare.
    """
    node = Space.nodes[id]
    return (
        node.cls.set([])
        >> node.attributes.set({})
        >> Space.entries[id].children.set({})
        >> Space.indexes.by_name[id].ids.set({})
    )
