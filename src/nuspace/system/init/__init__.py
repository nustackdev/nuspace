"""``nuspace.system.init``: ``/.init``, the plane the kernel seeds and runs, that starts planes when the space opens.

- ops: :func:`boot`, :func:`unboot`, over the boot list, and :func:`hold`,
  :func:`release`, over the planes another system plane keeps (:class:`Boot`).
- :mod:`.plane`: its fixed prog (:func:`run_main`), its cell and the driver.
"""

from .ops import boot, hold, release, unboot
from .plane import BY, CELL, MAIN, PROG, driver, run_main
from .shapes import NAME, PATH, Boot, boot_list, held_list


__all__ = [
    "BY",
    "CELL",
    "MAIN",
    "NAME",
    "PATH",
    "PROG",
    "Boot",
    "boot",
    "boot_list",
    "driver",
    "held_list",
    "hold",
    "release",
    "run_main",
    "unboot",
]
