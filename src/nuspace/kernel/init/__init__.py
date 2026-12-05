"""``nuspace.kernel.init``: ``/.init``, the plane the kernel seeds and runs, that starts planes when the space opens.

- :mod:`.shapes`: its state, the boot list and the held set (:class:`Boot`).
- :mod:`.ops`: :func:`boot`, :func:`unboot` over the boot list, :func:`hold`,
  :func:`release` over the planes another system plane keeps.
- :mod:`.plane`: its fixed prog (:func:`run_main`), its cell and the driver.
- :mod:`.planes`: :func:`ensure` and :func:`start`, what the kernel's driver
  calls, and :func:`install`, how other system planes are added and booted
  through it (nuverse's ``system_planes``, autoseed specs).

Namespaced, never re-exported at the top: ``nuspace.kernel.init.boot(...)``.
"""

from .ops import boot, hold, release, unboot
from .plane import BY, CELL, MAIN, PROG, driver, run_main
from .planes import INIT_ID, START_BY, ensure, install, plane_named, start
from .shapes import NAME, PATH, Boot, boot_list, held_list


__all__ = [
    "BY",
    "CELL",
    "INIT_ID",
    "MAIN",
    "NAME",
    "PATH",
    "PROG",
    "START_BY",
    "Boot",
    "boot",
    "boot_list",
    "driver",
    "ensure",
    "held_list",
    "hold",
    "install",
    "plane_named",
    "release",
    "run_main",
    "start",
    "unboot",
]
