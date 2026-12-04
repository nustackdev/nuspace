"""``nuspace.system.init``: ``/.init``, the plane the kernel seeds and runs, that starts planes when the space opens.

- ops: :func:`boot`, :func:`unboot`, over the boot list (:class:`Boot`).
- :mod:`.plane`: its fixed prog, its cell and the driver.
"""

from .ops import boot, unboot
from .plane import BY, CELL, MAIN, PROG, driver
from .shapes import NAME, PATH, Boot, boot_list


__all__ = ["BY", "CELL", "MAIN", "NAME", "PATH", "PROG", "Boot", "boot", "boot_list", "driver", "unboot"]
