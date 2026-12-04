"""init's own state: the plane's path and the boot list, kept in ``/.init``'s state."""

from __future__ import annotations

import nu
import nustd.kv
from nuspace.places import at


__all__ = ["NAME", "PATH", "Boot", "boot_list"]


#: The plane's name under root. A leading dot hides it in the sidebar.
NAME = ".init"

#: Where the kernel seeds it.
PATH = "/" + NAME


class Boot(nu.Shape):
    """init's state, in ``/.init``'s state.

    ``planes`` is the boot list: the ids of the planes init runs at every
    open, a set (dict of bool, point add and delete). Reach it through the
    plane's place: ``nuspace.at("/.init").state(Boot).planes``.
    """

    planes = nustd.kv.DictRef.slot(bool)


def boot_list(*, here: bool = False) -> nu.Nu:
    """The boot list's ref, by path: one name read. ``here``: from init's own cell (``..``).

    ``here`` is for init's own cell; every other caller finds the plane by path.
    """
    return (at("..") if here else at(PATH)).state(Boot).planes
