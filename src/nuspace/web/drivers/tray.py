"""The tray driver: the tray commands asked for one tab, sent to it in order. Host only.

A program anywhere asks through the store (:func:`nuspace.web.tray`); this
arm hears the tab's queue (``Conn.connections[sid].tray``), sends each
command on the tab's TrayRef and takes it off, oldest first. A command that
cannot be sent (the tab went) goes with the tab's row.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
from nuspace.ops.brackets import atomic
from nuspace.utils import keys_of

from ..shapes import Conn
from ._arms import Arms


if TYPE_CHECKING:
    from ..refs.tray import TrayRef


__all__ = ["tray_feed"]


def tray_feed(tray: TrayRef, sid: nu.StrArg) -> nu.Nu:
    """The tray commands of one tab, sent as they are asked. Never ends."""
    queue = Conn.connections[sid].tray

    def sent(at: nu.Nu) -> nu.Nu:
        key = nu.Str(at)

        def one(held: nu.ObjectRef) -> nu.Nu:
            command = nu.Dict(held)
            plane = nu.Str(command.get_item("plane", ""))
            go = nu.IfDo(
                nu.Str(command.get_item("op", "")) == "close",
                tray.close(plane),
                tray.open(plane, nu.Str(command.get_item("mode", ""))),
            )
            return go >> atomic(queue.del_item(key, missing_ok=True))

        return nu.let(one, held=atomic(queue[key].extract()))

    drained = nu.let(lambda held: nu.ForEachDo(nu.List(held), sent), held=atomic(keys_of(queue)))
    return Arms("tray").state("tray", atomic(queue.on_change()), drained)
