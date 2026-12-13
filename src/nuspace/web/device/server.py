"""Web's server: one arm per browser tab, the tab sessions, uploads and blobs.

Per tab, the arm is :func:`~.connection.connection`.

**The server** (:func:`server`) is what web's driver
(:func:`~nuspace.web.device.driver.driver`) runs beside nav. Every place it serves
at is handed to it; it picks none.

Beside the socket the server answers plain routes:

- ``POST /api/telemetry/space-loaded``: the browser saying a page loaded,
  queued as ``space_loaded`` (see :mod:`nuspace._telemetry`), so the browser
  never talks to PostHog and follows the same opt out.
- ``GET|HEAD /blobs/<id>`` and ``POST /blobs``: the blob store
  (``nuspace.Blobs``) served for leaves and downloads, taking uploads,
  same origin. The routes read a backend of their own, handed in by the
  assembly over the same store it binds around the driver, as a term read
  when the server opens, and held open beside the server (nustd's
  ``routes``, over :class:`PlacedBackend`). The routes run outside any
  tree, so they cannot read the bound one.
- ``POST /_nu/upload/{sid}``: the upload intake, where a tab posts a picked
  file's bytes when a cell asks for them. They land in the upload area
  (a dir the assembly picks, and wipes when it starts web), and a cell's
  worker reads them there by path (:class:`~.session.ConnectedSession`).
"""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

from starlette.responses import Response
from starlette.routing import Route

import nu
from nuspace import _telemetry
from nuspace.shapes import blobs as blob_mount
from nustd.blob.http.serving import routes as blob_routes
from nustd.ui.core import WsSession
from nustd.ui.hosting.uploads import uploads
from nustd.ws_server import SessionId, listen, run_once, session_for, sessions_fold

from .connection import connection
from .sessions import served_sessions


if TYPE_CHECKING:
    from starlette.requests import Request

    from nu.lang.runtime import Context
    from nustd.blob import BlobBackend


__all__ = [
    "BANNER",
    "ROUTES",
    "HeldBackend",
    "PlacedBackend",
    "server",
    "space_loaded",
    "tab_arm",
]


#: What the server calls itself when it is up.
BANNER = "nuspace"


class PlacedBackend:
    """The backend the blob routes read, placed when the server opens.

    The routes are built with the tree, before the backend is known: it
    is a term, read when its bracket opens (:class:`HeldBackend`), which
    places it here. Every attribute is the placed backend's.

    Raises:
        LookupError: Read before its bracket opened, or after it closed.
    """

    __slots__ = ("backend",)

    def __init__(self) -> None:
        self.backend: BlobBackend | None = None

    def __getattr__(self, name: str) -> object:
        # Only a backend's own attributes: never a dunder (pickle, copy) or the slot itself.
        if name.startswith("__") or name == "backend":
            raise AttributeError(name)
        if self.backend is None:
            msg = "the blob backend is placed when the server opens"
            raise LookupError(msg)
        return getattr(self.backend, name)


class HeldBackend(nu.Fabric):
    """A blob backend placed and held open for the span of its bracket: what the routes read.

    Args:
        placed: Where the routes read it.
        backend: The backend, not open yet, as its term yielded it.
    """

    def __init__(self, placed: PlacedBackend, backend: BlobBackend) -> None:
        self.placed = placed
        self.backend = backend

    def setup(self, ctx: Context) -> None:
        """Open the backend, then place it."""
        self.backend.open()
        self.placed.backend = self.backend

    def cleanup(self) -> None:
        """Take it away, then close it."""
        self.placed.backend = None
        self.backend.close()

    async def asetup(self, ctx: Context) -> None:
        """:meth:`setup` off the loop: a first open may make the store's files."""
        await asyncio.to_thread(self.setup, ctx)

    async def acleanup(self) -> None:
        """:meth:`cleanup` off the loop."""
        await asyncio.to_thread(self.cleanup)


async def space_loaded(request: Request) -> Response:
    """``POST /api/telemetry/space-loaded``: a page loaded. Queued, answered at once."""
    del request
    _telemetry.track("space_loaded")
    return Response(status_code=204)


#: The plain routes the server answers beside the socket.
ROUTES = (Route("/api/telemetry/space-loaded", space_loaded, methods=["POST"]),)


def server(
    *,
    host: nu.StrArg,
    port: nu.IntArg,
    static: nu.StrArg | nu.NoneArg,
    open_browser: nu.BoolArg,
    log_level: nu.StrArg,
    session_address: nu.StrArg,
    upload_root: nu.StrArg,
    blobs: nu.Nu,
) -> nu.With:
    """The server: one arm per tab, the tab sessions, uploads and blobs. Never returns.

    Needs the stores bound and the ``Blobs`` store in context, for the
    runs, and the listing scanned (:func:`~.specs.scan`). Every concrete
    place it serves at is given: what web's driver was handed. Each may be
    a term, read when the server opens.

    Args:
        host: The interface the server binds.
        port: The port the server binds.
        static: The wheel shipping the browser bundle. None serves the socket
            alone, eg for a vite dev server.
        open_browser: Open the URL once the server is up.
        log_level: How much the server says.
        session_address: ``host:port`` where workers reach the tab sessions.
        upload_root: The upload area's dir, absolute.
        blobs: A term yielding the backend the blob routes serve, not open
            yet: the same store as the ``Blobs`` spec the assembly binds
            around the driver.
    """
    sid = nu.Str(SessionId.sid)
    area, upload_routes = uploads(upload_root)
    placed = PlacedBackend()
    held_open = nu.Provide(HeldBackend, kwargs={"placed": placed, "backend": blobs})
    return nu.With(
        held_open,
        listen(
            session_cls=WsSession,
            static=static,
            host=host,
            port=port,
            log_level=log_level,
            banner=BANNER,
            open_browser=open_browser,
            routes=(*ROUTES, *upload_routes, *blob_routes(blob_mount, placed)),
        ),
        # After the server: the area follows its connections.
        area,
        served_sessions(session_address),
        body=sessions_fold(lambda tab: tab_arm(tab, connection(sid))),
    )


def tab_arm(tab: nu.StrArg, program: nu.Nu) -> nu.Nu:
    """One tab's arm in the server's fold: ``program`` once, under the tab's session.

    Args:
        tab: The tab id the fold hands its arm.
        program: What the tab runs, reading the id as ``SessionId.sid``.
    """
    # Once per tab: the fold respawns ended arms on every connect or
    # disconnect anywhere, and a tab rebooted because somebody else opened
    # one is wiped for no reason. ``run_once`` catches what the program
    # raises; the catch out here is for the session lookup alone: a tab that
    # closed before its arm started has nothing to run, and an arm error
    # would end the fold, and web with it.
    return nu.TryCatch(
        session_for(tab, run_once(program)), errors=LookupError, catch=lambda _e: nu.Noop()
    )
