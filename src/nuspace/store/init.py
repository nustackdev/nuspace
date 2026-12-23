"""Making a store ready: its fixed containers and the root cell."""

from __future__ import annotations

import nu
import nustd.kv as kv
import nustd.time
from nuspace.errors import Refused

from .space import FORMAT, ROOT, Space


__all__ = ["init_space", "new_node"]


def new_node(id: nu.StrArg) -> nu.Nu:
    """Write an empty node, with its empty children list and name index, so all can be read and watched."""
    node = Space.nodes[id]
    return (
        node.cls.set([])
        >> node.attributes.set({})
        >> Space.entries[id].children.set({})
        >> Space.indexes.by_name[id].ids.set({})
    )


def init_space() -> nu.Nu:
    """Make what is missing of a ``Space`` store. Safe to run on every open.

    Raises:
        Refused: The store has another format.
    """
    info, indexes = Space.info, Space.indexes
    return kv.atomic(
        nu.Reject(
            info.format.fallback(FORMAT) != FORMAT,
            "the store has format ",
            info.format,
            ", this nuspace reads ",
            FORMAT,
            exc_cls=Refused,
        )
        >> info.format.init(FORMAT)
        >> info.created_at.init(nustd.time.time())
        >> Space.nodes.init({})
        >> Space.entries.init({})
        >> Space.content.init({})
        >> indexes.parents.init({})
        >> indexes.by_name.init({})
        >> indexes.by_spec.init({})
        >> indexes.detached.init({})
        >> nu.IfDo(Space.nodes.contains(ROOT).not_(), new_node(ROOT))
    )
