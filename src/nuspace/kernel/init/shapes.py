"""init's own state: the plane's path and the boot list, kept in ``/.init``'s state."""

from __future__ import annotations

import nu
import nustd.kv
from nuspace.cell import Cell
from nuspace.kernel.here import Here


__all__ = ["NAME", "PATH", "Boot", "boot_list", "held_list"]


#: The plane's name under root. A leading dot hides it in the sidebar.
NAME = ".init"

#: Where the kernel seeds it.
PATH = "/" + NAME


class Boot(nu.Shape):
    """init's state, in ``/.init``'s state.

    ``planes`` is the boot list: the ids of the planes init runs at every
    open, a set (dict of bool, point add and delete). Reach it through the
    plane's place: ``Cell.from_path("/.init").state(Boot).planes``.

    ``held`` is the planes whose runs another system plane keeps (the
    supervisor's): init leaves them alone even when they are on the boot
    list, so such a plane gets that plane's run in an open, not a second
    one from init. A set, written by :func:`~.ops.hold` and
    :func:`~.ops.release`.
    """

    planes = nustd.kv.DictRef.slot(bool)
    held = nustd.kv.DictRef.slot(bool)


def boot_list(*, here: nu.BoolArg = False) -> nu.Nu:
    """The boot list's ref, by path: one name read. ``here``: from init's own cell (``..``).

    ``here`` (a bool, or a term yielding one) is for init's own cell; every
    other caller finds the plane by path.
    """
    return _init(here=here).state(Boot).planes


def held_list(*, here: nu.BoolArg = False) -> nu.Nu:
    """The held planes' ref (:attr:`Boot.held`), by path: one name read. ``here``: from init's own cell."""
    return _init(here=here).state(Boot).held


def _init(*, here: nu.BoolArg) -> Cell:
    """``/.init``: by path, or from init's own cell, its plane. Picked when it runs."""
    return Cell(nu.If(here, Cell.from_entry(Here.cell).parent(), Cell.from_path(PATH)))
