"""The system planes: ``/.init``, seeded by the kernel, and the planes installed through it.

- :mod:`.init`: ``/.init``, seeded and run by the kernel; starts the planes on its boot list.

Each folder holds its own ``shapes`` (its state, in its plane's state), its
``ops`` and its ``plane`` (its cells and their driver). They run without
any device. :func:`ensure` seeds ``/.init`` and :func:`start` asks for its
run: the kernel's driver calls both as it starts. Other system planes come
from install trees (:func:`install`), which add them under root and boot
them through ``/.init``: nuverse's (``nuverse.system.planes``: the
supervisor, the reactions, the home indexer, the desk pruner), autoseed
specs.

Namespaced, never re-exported at the top: ``nuspace.system.init.boot(...)``.
"""

from . import init
from .planes import BY, ensure, install, plane_named, start


__all__ = ["BY", "ensure", "init", "install", "plane_named", "start"]
