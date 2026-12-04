"""``nuspace.system.reactions``: the system plane that runs a plane when something changes.

- ops: :func:`add`, :func:`remove`, :func:`clear`; :func:`source`, a reaction's prog.
- :mod:`.plane`: its park cell, :func:`react` (a reaction's program), :func:`up_plane`,
  :func:`install` (``/.reactions``).
- shapes: :class:`Registry` (by plane), :class:`Reaction` (a reaction's plane and run).
"""

from .ops import add, clear, remove, source
from .plane import PARK_PROG, install, react, up_plane
from .shapes import NAME, PATH, Reaction, ReactionIds, Registry, registry


__all__ = [
    "NAME",
    "PARK_PROG",
    "PATH",
    "Reaction",
    "ReactionIds",
    "Registry",
    "add",
    "clear",
    "install",
    "react",
    "registry",
    "remove",
    "source",
    "up_plane",
]
