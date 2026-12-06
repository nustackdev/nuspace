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
tab (:meth:`~nuspace.web.utils.Arms.event`).

**Undo.** A delete toast's Undo comes back on the tab's toaster
(:func:`undo_feed`): the plane or the cells restored, in one commit, each
back where it was.

**The server** (:func:`server`) is what web's driver
(:func:`~nuspace.web.driver.driver`) runs beside nav. Every place it serves
at is handed to it; it picks none.

Beside the socket the server answers plain routes:

- ``POST /api/telemetry/space-loaded``: the browser saying a page loaded,
  queued as ``space_loaded`` (see :mod:`nuspace._telemetry`), so the browser
  never talks to PostHog and follows the same opt out.
- ``GET|HEAD /blobs/<id>`` and ``POST /blobs``: the blob store
  (``nuspace.Blobs``) served for leaves and downloads, taking uploads,
  same origin. The routes read a backend of their own, handed in by the
  assembly over the same store it binds around the driver, and held open
  beside the server (nustd's ``serve_blobs``). The routes run outside any
  tree, so they cannot read the bound one.
- ``POST /_nu/upload/{sid}``: the upload intake, where a tab posts a picked
  file's bytes when a cell asks for them. They land in the upload area
  (a dir the assembly picks, and wipes when it starts web), and a cell's
  worker reads them there by path (:class:`~.session.ConnectedSession`).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from starlette.responses import Response
from starlette.routing import Route

import nu
import nuspace
from nuspace import _telemetry
from nuspace.cell import CellRef
from nuspace.ops.brackets import atomic
from nuspace.shapes import blobs as blob_mount
from nustd.blob.http.serving import serve_blobs
from nustd.ui.core import WsSession
from nustd.ui.uploads import uploads
from nustd.ws_server import SessionId, listen, run_once, session_for, sessions_fold

from . import ops as web
from .desks.feed import desks_feed
from .session import served_sessions
from .shapes import Conn, Web
from .shell import Shell
from .sidebar import registered_entries, sidebar_feed
from .utils import Arms, cells_ui, field_dict, field_ids, field_str
from .viewer import on_open, slash_entries, viewer_feed


if TYPE_CHECKING:
    from starlette.requests import Request

    from nustd.blob import BlobBackend
    from nustd.ui.core import Ref

    from .specs import Specs


__all__ = [
    "BANNER",
    "OPEN_WAIT",
    "ROUTES",
    "connection",
    "pane_arm",
    "server",
    "space_loaded",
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
    landing = nuspace.Space.nodes.on_children_change()
    absent = planes.iter().filter(lambda p: nuspace.cell.exists(CellRef.of("~", p)).not_())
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
                shown = nuspace.cell.exists(CellRef.of("~", plane)).and_(
                    row.kind.fallback("") == "plane"
                )
                return atomic(nu.IfDo(skip.not_().and_(shown), web.visit(CellRef.of("~", plane))))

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
        return atomic(nu.ForEachDo(ids, lambda c: nuspace.cell.restore(CellRef.of("~", c))))

    return nu.ParallelAsync(
        arms.event(
            "plane.restore",
            toasts.on_restore_plane(),
            lambda ev: atomic(nuspace.cell.restore(CellRef.of("~", field_str(ev, "plane_id")))),
        ),
        arms.event("cell.restore", toasts.on_restore_cells(), cells),
    )


def connection(sid: nu.StrArg, *, specs: Specs) -> nu.Nu:
    """What one browser tab runs, with its session bound. Never ends.

    Built when the tab connects, from the device's listing as it is then
    (:mod:`.specs`): its PlaneSpecs, what the sidebar can create, and its
    CellSpecs, for the viewer's ``/`` menu.

    Args:
        sid: The tab id.
        specs: The device's listing, scanned already (:func:`~.specs.listing`).
    """
    reg = specs.registry
    planes, cells = list(reg.planes.values()), list(reg.cells.values())
    arms = Arms("device", Shell.toast)
    boot = Shell.boot(slash_entries(cells), registered_entries(planes))
    feeds = boot >> nu.ParallelAsync(
        sidebar_feed(Shell.sidebar, sid, planes, Shell.toast, specs),
        viewer_feed(Shell.viewer, sid, cells, Shell.toast, planes),
        desks_feed(Shell.desks, Shell.toast),
        undo_feed(Shell.toast),
    )
    gone = atomic(nu.IfDo(Conn.connections.contains(sid), web.close_tab(sid)))
    return nu.TryCatch(
        atomic(web.open_tab(sid)) >> nu.ParallelAsync(pane_arm(Shell.viewer, sid, arms), feeds),
        finally_=gone,
    )


async def space_loaded(request: Request) -> Response:
    """``POST /api/telemetry/space-loaded``: a page loaded. Queued, answered at once."""
    del request
    _telemetry.track("space_loaded")
    return Response(status_code=204)


#: The plain routes the server answers beside the socket.
ROUTES = (Route("/api/telemetry/space-loaded", space_loaded, methods=["POST"]),)


def server(
    *,
    specs: Specs,
    host: str,
    port: int,
    static: str | None,
    open_browser: bool,
    log_level: str,
    session_address: str,
    upload_root: str,
    blobs: BlobBackend,
) -> nu.With:
    """The server: one arm per tab, the tab sessions, uploads and blobs. Never returns.

    Needs the stores bound and the ``Blobs`` store in context, for the
    runs. Every concrete place it serves at is given: what web's driver
    was handed.

    Args:
        specs: The device's listing (:class:`~.specs.Specs`), scanned
            already: each tab is built from it as it connects.
        host: The interface the server binds.
        port: The port the server binds.
        static: The wheel shipping the browser bundle. None serves the socket
            alone, eg for a vite dev server.
        open_browser: Open the URL once the server is up.
        log_level: How much the server says.
        session_address: ``host:port`` where workers reach the tab sessions.
        upload_root: The upload area's dir, absolute.
        blobs: The backend the blob routes serve, not open yet: the same
            store as the ``Blobs`` spec the assembly binds around the driver.
    """
    sid = nu.Str(SessionId.sid)
    area, upload_routes = uploads(upload_root)
    held, blob_routes = serve_blobs({blob_mount: blobs})
    return nu.With(
        *held,
        listen(
            session_cls=WsSession,
            static=static,
            host=host,
            port=port,
            log_level=log_level,
            banner=BANNER,
            open_browser=open_browser,
            routes=(*ROUTES, *upload_routes, *blob_routes),
        ),
        # After the server: the area follows its connections.
        area,
        served_sessions(session_address),
        body=sessions_fold(
            lambda tab: session_for(
                tab,
                # Once per tab: the fold respawns ended arms on every connect
                # or disconnect anywhere, and a tab rebooted because somebody
                # else opened one is wiped for no reason.
                run_once(connection(sid, specs=specs)),
            )
        ),
    )
