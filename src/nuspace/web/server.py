"""The Spec ``web``: the server, and a Cell for each window, which comes back to it by its name."""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nustd.kv as kv
import nustd.ui as ui
from nucell.cell import Cell, add
from nucell.run import Here, run
from nucell.spec import Spec
from nucell_std.blob import blob_routes
from nuspace.session import served_sessions
from nustd.ui.core import WsSession
from nustd.ui.hosting.uploads import uploads
from nustd.ws_server import listen, run_once, session_for, sessions_fold

from .tab import TAB


if TYPE_CHECKING:
    from starlette.websockets import WebSocket

    from nustd.ui.core.protocol import Frame


__all__ = ["WEB", "Serving", "Window", "web"]


class Serving(nu.Shape):
    """Where one start of a space serves. Bound around ``ctl``, as it is not for the Cell to keep."""

    host = nu.StrRef.slot()
    port = nu.IntRef.slot()
    #: Whether to open a browser once it is up.
    open_browser = nu.BoolRef.slot()
    #: The directory for files on their way from a window. It is removed when the server stops.
    uploads = nu.StrRef.slot()


class Window(WsSession):
    """The connection of a window. ``tab`` is the name the window gave itself, the same after a reload."""

    def __init__(self, ws: WebSocket) -> None:
        super().__init__(ws)
        self.tab = ws.query_params.get("tab", "")

    async def _write(self, frame: Frame) -> None:
        """As any session, a window that has gone raises ``ConnectionError``."""
        from starlette.websockets import WebSocketDisconnect

        try:
            await super()._write(frame)
        # The second is what starlette says of every frame after the first.
        except (WebSocketDisconnect, RuntimeError) as error:
            msg = "the window has gone"
            raise ConnectionError(msg) from error


def web() -> nu.Nu:
    """The program of ``/web``: serve, and run the Cell of each window for as long as it is open.

    The Cell of a window that closes stays, under ``tabs`` beside it. It needs
    :class:`Serving` and ``Blobs``, which it serves, and never ends by itself.
    """
    tabs = Cell.from_id(Here.cell) / "tabs"

    def window(name: nu.Ref) -> nu.Nu:
        cell = tabs / nu.Str(name)
        new = add(tabs, name, cls=["tab"], spec="nuspace.tab", version=TAB.version)
        return kv.atomic(nu.IfDo(cell.exists().not_(), new)) >> run(cell)

    named = nu.let(window, name=nu.GetAttr(nu.FabricRef(ui.Session), "tab"))
    area, intake = uploads(Serving.uploads)
    served = listen(
        session_cls=Window,
        static="nuspace_ui",
        routes=nu.List(intake) + blob_routes(),
        host=Serving.host,
        port=Serving.port,
        open_browser=Serving.open_browser,
        banner="nuspace",
    )
    return nu.With(
        served,
        area,
        served_sessions("127.0.0.1:0"),
        # A server that comes back finds its windows open already.
        body=Serving.open_browser.set(False)
        >> sessions_fold(lambda sid: session_for(sid, run_once(named))),
    )


WEB = Spec("web", "0.1.0", web)
