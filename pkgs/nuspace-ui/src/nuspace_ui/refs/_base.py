"""The base every ref nuspace mounts on a browser is built from: a mark, and the two halves idiom.

**The two halves**, stated once so no ref respells them:

- An event rides a path of its own, ``(*<ref>, "ops", <op>)``, so the path is
  the discrimination and a feed binds one arm per op. The op name is one
  segment and keeps its dots: ``planes.open`` is a name, not two levels.
- A write rides the ref's own path, tagged with an ``op`` key in the payload,
  because the browser registers one handler per node and a write to a path
  with no handler is dropped.

A worker unpickles the refs, so this module imports only ``nu`` and
``nustd.ui``: no op, no driver, no device.
"""

from __future__ import annotations

import nu
from nustd.ui.core import Changed, Ref, Write


__all__ = ["OPS", "ChannelRef", "MountedRef", "event", "toast", "write"]


#: The segment every event path sits under, so the ops namespace never
#: collides with a write path or a nested field of the ref.
OPS = "ops"


class MountedRef(Ref):
    """Base for every ref nuspace itself mounts on a browser. A mark.

    A chain rooted on one of these was put there by nuspace, which is what
    tells it from a cell's own bare chain.
    """


class ChannelRef(MountedRef):
    """One wire path under a ref, and nothing else.

    Only ever subscribed through: nothing reads or writes one, so the browser
    never makes a node for it.
    """


def event(ref: Ref, op: str) -> Changed:
    """Subscribe to ``(*<ref>, "ops", <op>)``."""
    return Changed(ChannelRef(op, parent_ref=ChannelRef(OPS, parent_ref=ref)))


def write(ref: Ref, op: str, **fields: object) -> nu.Nu:
    """One tagged write frame on the ref's own path."""
    return Write(ref, nu.Dict.of(op=op, **fields))


def toast(ref: Ref, kind: nu.StrArg, message: nu.StrArg) -> nu.Nu:
    """Show a toast on the tab: an error's type as its title, its message under it."""
    return write(ref, "show", type=kind, message=message)
