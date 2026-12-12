"""Web's server: one arm per browser tab, the tab sessions, uploads and blobs.

A device is a way into the space with its own store: it calls ops like
anyone. Per tab, one arm:

1. ``web.open_tab(sid)``: the tab's ``Conn.connections[sid]`` row;
2. in parallel: the pane arm, and the shell boot followed by the sidebar,
   viewer and desks feeds. The pane arm subscribes beside the boot rather than
   after it, so the browser's first ``planes.open`` cannot land before
   anybody listens;
3. on every way out, ``web.close_tab(sid)``: nav stops its panes' runs.

**The pane arm.** The viewer's ``planes.open`` carries the full ordered
list of open panes by their own ids, left to right, the plane each shows
and each pane's params. It becomes ``web.set_panes`` (the order whole: a
new pane gets its row, nav runs it when the web viewer draws it), then
``web.set_pane_params`` for each pane whose params moved, and
``web.reveal`` for each plane newly open, all in one Conn commit, then
``web.visit`` for each plane newly open (not a plane a role names, nor one
missing). The reveal opens the sidebar branches above a new
pane's plane for this tab, so the tree reships with its row in reach: the
browser never climbs a tree that holds only open branches.
The cells of every pane leaving the list are erased as drawn first, one
frame per pane, so nothing of a closed pane stays on screen. The browser opens a new plane
as soon as its create comes back, so the arm waits a moment for a plane
new to the list before it asks.

**A failed interaction toasts.** Every browser event, ``planes.open``
included, runs under one guard: its error's type and message show on the
tab (:meth:`~nuspace.web.ui.utils.Arms.event`).

**Undo.** A delete toast's Undo comes back on the tab's toaster
(:func:`undo_feed`): the plane or the cells restored, in one commit, each
back where it was.

**The server** (:func:`server`) is what web's driver
(:func:`~nuspace.web.server.driver.driver`) runs beside nav. Every place it serves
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
import nuspace
from nuspace import _telemetry
from nuspace.cell import Cell
from nuspace.ops.brackets import atomic
from nuspace.shapes import blobs as blob_mount
from nustd.blob.http.serving import routes as blob_routes
from nustd.ui.core import WsSession
from nustd.ui.hosting.uploads import uploads
from nustd.ws_server import SessionId, listen, run_once, session_for, sessions_fold

from .. import ops as web
from ..ops.specs import held
from ..shapes import Conn, Web
from ..ui.desks.feed import desks_feed
from ..ui.shell import Shell
from ..ui.sidebar import sidebar_feed
from ..ui.sidebar.interactions import set_registered
from ..ui.utils import Arms, cells_ui, field_dict, field_ids, field_str
from ..ui.viewer import on_open, viewer_feed
from ..ui.viewer.interactions import set_cell_specs
from .sessions import served_sessions


if TYPE_CHECKING:
    from starlette.requests import Request

    from nu.lang.runtime import Context
    from nustd.blob import BlobBackend
    from nustd.ui.core import Ref


__all__ = [
    "BANNER",
    "OPEN_WAIT",
    "ROUTES",
    "PlacedBackend",
    "connection",
    "listing_feed",
    "pane_arm",
    "server",
    "space_loaded",
    "tab_arm",
    "undo_feed",
]


#: What the server calls itself when it is up.
BANNER = "nuspace"

#: How long the pane arm waits for a plane new to the list to land, in seconds:
#: the browser opens a plane it creates while the create is in flight.
OPEN_WAIT = 2.0


def _landed(planes: nu.List) -> nu.Nu:
    """Wait for every plane to be in the space, capped at :data:`OPEN_WAIT`.

    A create may still be in flight. What never lands opens anyway: the
    viewer says it is missing. No second wait for a web row: every plane
    shows on the web, its view is optional.
    """
    # Each plane's ``kind``: written once, by its add, in the commit that places it.
    landing = nu.OnAnyEach(planes, lambda p: nuspace.Space.nodes[nu.Str(p)].kind.on_change())
    absent = planes.iter().filter(lambda p: nuspace.cell.exists(Cell.from_id(p)).not_())
    ready = nu.Int(nu.Count(absent)) == 0
    waited = nu.WaitUntil(atomic(landing), atomic(ready), after=(0.05, 0.2, 0.5))
    return nu.Timeout(OPEN_WAIT, waited, on_timeout=nu.Noop())


def pane_arm(viewer: Ref, sid: nu.StrArg, arms: Arms) -> nu.Nu:
    """The tab's panes, as the viewer has them open. Never ends.

    Per ``planes.open``: erase what closed, wait for planes new to the
    list, then ``set_panes``, the params that moved and the sidebar path
    to each plane newly open, then a visit for each plane newly open. Each
    step is its own commit, Conn then Web.
    """
    tab = Conn.connections[sid]

    def route(event: nu.Nu) -> nu.Nu:
        wanted = field_ids(event, "pane_ids")
        planes = field_dict(event, "planes")
        given = field_dict(event, "params")

        def opened(held: nu.ObjectRef) -> nu.Nu:
            before = nu.Dict(held)

            def shows(at: nu.Nu) -> nu.Str:
                return nu.Str(planes.get_item(nu.Str(at), ""))

            def kept(at: nu.Nu) -> nu.Bool:
                pane = nu.Str(at)
                return before.contains(pane).and_(nu.Str(before.get_item(pane, "")) == shows(pane))

            new = wanted.iter().filter(lambda p: kept(p).not_()).to_list()
            shown_new = nu.List(new).iter().map(shows).filter(lambda p: nu.Str(p) != "")
            fresh = nu.List(nu.Collect(nu.Unique(nu.Iter(shown_new.to_list()))))
            gone = nu.list(before.keys()).iter().filter(lambda p: kept(p).not_()).to_list()

            def params(at: nu.Nu) -> nu.Nu:
                pane = nu.Str(at)
                pairs = nu.Dict(given.get_item(pane, nu.Dict.create()))
                moved = tab.panes[pane].params.fallback({}) != pairs
                return nu.IfDo(moved, web.set_pane_params(sid, pane, pairs))

            def visited(at: nu.Nu) -> nu.Nu:
                # A plane a role names lives in the sidebar's nav section: no visit.
                plane = nu.Str(at)
                skip = nu.list(Web.roles.values()).contains(plane)
                # A pane told it is missing is no visit; nor is a cell (``visit`` refuses it).
                row = nuspace.Space.nodes[plane]
                shown = nuspace.cell.exists(Cell.from_id(plane)).and_(
                    row.kind.fallback("") == "plane"
                )
                return atomic(nu.IfDo(skip.not_().and_(shown), web.visit(Cell.from_id(plane))))

            return (
                nu.ForEachDo(gone, lambda p: cells_ui(viewer, nu.Str(p)).erase())
                >> _landed(fresh)
                >> atomic(
                    web.set_panes(sid, wanted, planes)
                    >> nu.ForEachDo(wanted, params)
                    >> nu.ForEachDo(fresh, lambda p: web.reveal(sid, nu.Str(p)))
                )
                >> nu.ForEachDo(fresh, visited)
            )

        def shown(at: nu.Nu) -> nu.Nu:
            pane = nu.Str(at)
            return nu.List.of(pane, tab.panes[pane].plane.fallback(""))

        listed = nu.If(
            tab.order.exists(), nu.list(tab.order).iter().map(shown).to_list(), nu.Literal([])
        )
        return nu.let(opened, held=nu.dict(atomic(listed)))

    return arms.event("open", on_open(viewer), route)


def undo_feed(toasts: Ref) -> nu.Nu:
    """The Undos of the browser's delete toasts: a plane, or cells, restored. Never ends.

    The cells come back in one commit, in the order sent: if one cannot
    (its plane went since, its key was taken) none does, and the tab is
    told why.
    """
    arms = Arms("undo", toasts)

    def cells(ev: nu.Nu) -> nu.Nu:
        ids = field_ids(ev, "cell_ids")
        return atomic(nu.ForEachDo(ids, lambda c: nuspace.cell.restore(Cell.from_id(c))))

    return nu.ParallelAsync(
        arms.event(
            "plane.restore",
            toasts.on_restore_plane(),
            lambda ev: atomic(nuspace.cell.restore(Cell.from_id(field_str(ev, "plane_id")))),
        ),
        arms.event("cell.restore", toasts.on_restore_cells(), cells),
    )


def listing_feed(viewer: Ref, sidebar: Ref) -> nu.Nu:
    """The menus of one tab, from the listing held: shipped at once and again on every scan. Never ends.

    The viewer gets the ``/`` menu's entries, the sidebar the ``+`` popup's
    (:mod:`.specs`). A reload chip pressed in any tab rescans, and every
    tab ships its menus again.
    """

    def ship(got: nu.ObjectRef) -> nu.Nu:
        listed = nu.Dict(got)
        return set_cell_specs(viewer, nu.List(listed["cells"])) >> set_registered(
            sidebar, nu.List(listed["planes"])
        )

    shipped = nu.let(ship, got=atomic(held()))
    return Arms("listing").state("listing", atomic(Conn.listing.on_change()), shipped)


def connection(sid: nu.StrArg) -> nu.Nu:
    """What one browser tab runs, with its session bound. Never ends.

    Its menus and the specs a cell's or plane's info names come from the
    listing the store holds (:mod:`.specs`), read as it runs: the same
    term serves every tab, and a rescan reaches the tabs already open.

    Args:
        sid: The tab id.
    """
    arms = Arms("device", Shell.toast)
    feeds = Shell.boot() >> nu.ParallelAsync(
        listing_feed(Shell.viewer, Shell.sidebar),
        sidebar_feed(Shell.sidebar, sid, Shell.toast),
        viewer_feed(Shell.viewer, sid, Shell.toast),
        desks_feed(Shell.desks, Shell.toast),
        undo_feed(Shell.toast),
    )
    gone = atomic(nu.IfDo(Conn.connections.contains(sid), web.close_tab(sid)))
    return nu.TryCatch(
        atomic(web.open_tab(sid)) >> nu.ParallelAsync(pane_arm(Shell.viewer, sid, arms), feeds),
        finally_=gone,
    )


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
