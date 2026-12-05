"""Web's two terms: :func:`init`, once per space, and :func:`driver`, its whole life at every start.

:func:`init` makes web's stores' containers and the Favorites desk; it
seeds no planes. An assembly runs it when it inits a space, after core's
and the kernel's; the planes web shows (home, settings, search, ...) come
from installed specs' install trees (nuverse's system planes), run at
the same init.
:func:`driver`, from Conn cleared to the server and nav::

    Conn cleared         one commit, then its containers made again: no tab
                         of a web before outlives it
    nav's runs stopped   every live plane run asked ``by="nav"``: their tabs
                         are gone with Conn
    specs scanned        the device's listing (:mod:`.specs`), kept
    server + nav         side by side, never returning

It works on the shapes (Space, State, Web, Conn) and on what it finds in
context: the stores bound and the ``Blobs`` store. It picks no file, port,
address or process: the assembly hands it the server's interface, the
session address workers reach the tabs at, and the upload dir; the
assembly hands the kernel the ``.web`` selector (:mod:`.selectors`) built from
the same two.
Conn is cleared by a commit, never by a deleted file: a worker may hold
the store open.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nustd.kv

from . import desks
from . import nav as _nav
from .desks.model import FAVORITES
from .shapes import Web
from .specs import Specs, listing
from .stores import init_conn, init_web, reset_conn


if TYPE_CHECKING:
    from collections.abc import Sequence

    from nustd.blob import BlobBackend


__all__ = ["driver", "ensure_favorites", "init"]


def init() -> nu.Nu:
    """Web's init: the Web and Conn containers, a commit each, then Favorites. Idempotent. Seeds no planes.

    Needs the stores bound and core's init run before it. The planes web
    shows (home, settings, search, ...) come from installed specs' install
    trees, run by the assembly. A closed Favorites stays closed.
    """
    return nustd.kv.atomic(init_web()) >> nustd.kv.atomic(init_conn()) >> ensure_favorites()


def ensure_favorites() -> nu.Nu:
    """The Favorites desk, made once per space, empty, last among the desks (first on a new space). One Web commit, once.

    Made only while ``Web.desks_seeded`` is not set, and it sets it: a
    closed Favorites never comes back. Its id is minted as the browser
    mints them.
    """
    fresh = Web.desks_seeded.fallback(False).not_()
    made = desks.create_desk(FAVORITES) >> Web.desks_seeded.set(True)
    return nustd.kv.atomic(nu.IfDo(fresh, made))


def _cleared() -> nu.Nu:
    """Conn emptied in one commit, then its containers made where missing."""
    return nustd.kv.atomic(reset_conn()) >> nustd.kv.atomic(init_conn())


def driver(
    *,
    extensions: Sequence[str] | None = None,
    host: str,
    port: int,
    static: str | None,
    open_browser: bool,
    log_level: str,
    session_address: str,
    upload_root: str,
    blobs: BlobBackend,
) -> nu.Nu:
    """Web, its whole life: Conn cleared, nav's old runs stopped, then server and nav.

    Never returns. Needs the stores bound and the ``Blobs`` store around
    it, and :func:`init` run on the space once; makes none of them. Building it imports the web server, so a worker
    never calls it.

    Args:
        extensions: The packages whose specs the space takes, by entry
            point name. None takes every installed one.
        host: The interface the server binds.
        port: The port the server binds.
        static: The wheel shipping the browser bundle. None serves the
            socket alone, eg for a vite dev server.
        open_browser: Open the URL once the server is up.
        log_level: How much the server says.
        session_address: ``host:port`` where workers reach the tab sessions,
            the assembly's choice. The kernel's ``.web`` selector is handed the same.
        upload_root: The upload area's dir, absolute, the assembly's choice.
            Wiping it before start is the assembly's too.
        blobs: The backend the server's blob routes serve, not open yet:
            the same store as the ``Blobs`` spec the assembly binds around
            the driver.
    """
    # Here, not at the top: importing nuspace.web must not load the server.
    from .device import server

    specs = Specs(extensions)
    # Built when it runs, after the scan: each tab is built from the listing.
    served = nu.MEval(
        nu.Literal(
            factory=server,
            specs=specs,
            host=host,
            port=port,
            static=static,
            open_browser=open_browser,
            log_level=log_level,
            session_address=session_address,
            upload_root=upload_root,
            blobs=blobs,
        )
    )
    return _cleared() >> _nav.stop_left() >> listing(specs) >> nu.ParallelAsync(served, _nav.nav())
