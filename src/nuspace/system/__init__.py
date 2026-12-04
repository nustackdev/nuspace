"""The system planes: ``/.init``, seeded by the kernel, and the planes installed through it.

- :mod:`.init`: ``/.init``, seeded and run by the kernel; starts the planes on its boot list.
- :mod:`.reactions`: runs a plane when something changes (moves to nuverse
  with web's indexer and pruner).

Each folder holds its own ``shapes`` (its state, in its plane's state), its
``ops`` and its ``plane`` (its cells and their driver). They run without
any device. :func:`ensure` seeds ``/.init`` and :func:`start` asks for its
run: the kernel's driver calls both as it starts. Other system planes come
from install trees (:func:`install`), which add them under root and boot
them through ``/.init``: the reactions' (``reactions.install()``) here,
the supervisor's in nuverse (``nuverse.system.planes.supervisor``), an
autoseed spec.

Namespaced, never re-exported at the top: ``nuspace.system.reactions.add(...)``.
"""

from . import init, reactions
from .planes import BY, ensure, install, plane_named, start


__all__ = ["BY", "ensure", "init", "install", "plane_named", "reactions", "start"]
