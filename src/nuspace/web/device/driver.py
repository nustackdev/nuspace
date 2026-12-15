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
    specs scanned        the listing held at ``Conn.listing`` (:mod:`.specs`)
    server + nav         side by side, never returning

The whole of it is one term, built once: every tab reads the listing from
the store when it runs, and the upload dir and the blob backend are values
read where their brackets open.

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

import nu
import nustd.kv

from ..ops import desks
from ..ops.desks.model import FAVORITES
from ..ops.specs import scan
from ..shapes import Web
from ..stores import init_conn, init_web, reset_conn
from . import nav as _nav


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
    extensions: nu.ListArg[str] | nu.NoneArg = None,
    host: nu.StrArg,
    port: nu.IntArg,
    static: nu.StrArg | nu.NoneArg,
    open_browser: nu.BoolArg,
    log_level: nu.StrArg,
    session_address: nu.StrArg,
    upload_root: nu.StrArg,
    blobs: nu.Nu,
) -> nu.Nu:
    """Web, its whole life: Conn cleared, nav's old runs stopped, the specs scanned, then server and nav.

    Never returns. Needs the stores bound and the ``Blobs`` store around
    it, and :func:`init` run on the space once; makes none of them. Building it imports the web server, so a worker
    never calls it. Every argument may be a term, read when it runs.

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
            the assembly's choice. Nav names it in the env of every run it
            adds, where the kernel's ``.web`` selector reads it.
        upload_root: The upload area's dir, absolute, the assembly's choice.
            Wiping it before start is the assembly's too.
        blobs: A term yielding the backend the server's blob routes serve,
            not open yet: the same store as the ``Blobs`` spec the assembly
            binds around the driver. Read when the server opens.
    """
    # Here, not at the top: importing nuspace.web must not load the server.
    from .server import server

    served = server(
        host=host,
        port=port,
        static=static,
        open_browser=open_browser,
        log_level=log_level,
        session_address=session_address,
        upload_root=upload_root,
        blobs=blobs,
    )
    return (
        _cleared()
        >> _nav.stop_left()
        >> scan(extensions)
        >> nu.ParallelAsync(served, _nav.nav(session_address))
    )
