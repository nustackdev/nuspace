"""Moving a Cell somewhere else in the space."""

from __future__ import annotations

import nu
import nustd.kv as kv
from nuspace.page.recipe import can_go, put


__all__ = ["move"]


def move(id: nu.StrArg, into: nu.StrArg, before: nu.StrArg = "") -> nu.Nu:
    """Put the Cell ``id`` into another, or elsewhere in the one it is in. One commit.

    Its name stays when it is free there, else it gets a number, as with
    :func:`~nuspace.page.put`.

    Args:
        id: The Cell, which goes with all inside it.
        into: The Cell it goes in.
        before: The child of ``into`` that comes after it. It comes last with
            ``""``, and also when that one is no longer there.

    Raises:
        Refused: ``into`` is ``id`` or inside it, or one of the two isn't in the space.
    """
    ids = nu.List.of(id)
    return kv.atomic(can_go(ids, into) >> put(ids, into, before=before))
