"""The ops over ``/.init``'s boot list and held set.

Bare terms over ``/.init``'s state, the caller brackets them
(``nuspace.atomic``): each writes State and reads Space, one commit. The
driver (:mod:`.plane`) runs what the list names.
"""

from __future__ import annotations

import nu
from nuspace.errors import Exists, Missing
from nuspace.utils.checks import node_live

from .shapes import boot_list, held_list


__all__ = ["boot", "hold", "release", "unboot"]


def boot(plane: nu.StrArg, *, exists_ok: nu.BoolArg = False) -> nu.Nu:
    """Put a plane on the boot list: from then on init runs it once in every open.

    Now too, unless it already ran in this open (by anyone) or is live. A
    held plane is left to whoever holds it (see :mod:`.plane`). Cost:
    O(depth), a few reads and 1 key.

    Args:
        plane: The plane's id.
        exists_ok: A plane already on the list is fine. A bool, or a term yielding one.

    Raises:
        Missing: No plane with that id.
        Removed: It is removed.
        Exists: It is on the list already, unless ``exists_ok``.
    """
    planes = boot_list()
    listed = nu.RaiseIf(
        planes[plane].exists(), "plane ", plane, " is booted already", exc_cls=Exists
    )
    return (
        node_live(plane, "plane")
        >> nu.IfDo(exists_ok, nu.Noop(), listed)
        >> planes.set_item(plane, True)
    )


def unboot(plane: nu.StrArg, *, missing_ok: nu.BoolArg = False) -> nu.Nu:
    """Take a plane off the boot list. A run already going is left alone. Cost: O(1), 1 key.

    Args:
        plane: The plane. Its node is not read: a removed plane comes off too.
        missing_ok: A plane not on the list is fine. A bool, or a term yielding one.

    Raises:
        Missing: It is not on the list, unless ``missing_ok``.
    """
    planes = boot_list()
    unlisted = planes[plane].exists().not_()
    refused = nu.RaiseIf(unlisted, "plane ", plane, " is not booted", exc_cls=Missing)
    return nu.IfDo(missing_ok, nu.Noop(), refused) >> planes.del_item(plane, missing_ok=True)


def hold(plane: nu.StrArg) -> nu.Nu:
    """Hold a plane: init leaves its runs to the caller, boot list or not. Cost: O(1), 1 key.

    What a system plane that keeps planes up itself writes (the supervisor,
    when it supervises one), so init never adds a second run of it in an
    open. Holding a held plane is fine.
    """
    return held_list().set_item(plane, True)


def release(plane: nu.StrArg) -> nu.Nu:
    """Release a held plane: init boots it again when it is on the boot list. Cost: O(1), 1 key.

    Releasing a plane not held is fine.
    """
    return held_list().del_item(plane, missing_ok=True)
