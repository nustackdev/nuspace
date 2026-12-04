"""The system planes: ``/.init``, seeded by the kernel, and the planes installed through it.

- :mod:`.init`: ``/.init``, seeded and run by the kernel; starts the planes on its boot list.
- :mod:`.supervisor`: restarts planes whose runs end, per policy.
- :mod:`.reactions`: runs a plane when something changes.

Each folder holds its own ``shapes`` (its state, in its plane's state), its
``ops`` and its ``plane`` (its cells and their driver). They run without
any device. :func:`ensure` seeds ``/.init`` and :func:`start` asks for its
run: the kernel's driver calls both as it starts. The supervisor and the
reactions come from their install trees (``supervisor.install()``,
``reactions.install()``), which add them under root and boot them through
``/.init``.

Namespaced, never re-exported at the top: ``nuspace.system.supervisor.supervise(...)``.
"""

from . import init, reactions, supervisor
from .planes import BY, ensure, install, plane_named, start


__all__ = ["BY", "ensure", "init", "install", "plane_named", "reactions", "start", "supervisor"]
