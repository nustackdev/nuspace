"""local.infra, local.kernel and local.web: one component each, in the process that runs the term.

A local space runs in three layers, each assuming the ones under it:

- **infra**, what the space runs on: the notification server, owned by
  this process and gone with it (nustd's keeper watches it).
- **kernel**, the kernel's driver. It needs infra up.
- **devices**, web today. It needs the kernel running, so infra too.

The drivers never check what they run on: if infra goes under a kernel,
the kernel fails as it fails. Every check is here, at the entry point,
once, at its start (:func:`~..blocks.required.required`): the kernel refuses
with no infra answering, web with no kernel lock held. Each waits a short
grace for what it needs starting beside it, and the kernel up to
:data:`INFRA_WAIT` seconds while infra's lock is held. A kernel that stops
leaves infra and web up; web's tabs hear again once a kernel is back.

Each takes its own lock, so one of each runs on a space, in one process
or several. None makes or inits a space: each refuses one whose init has
not run (``local.init``). Only infra takes a throwaway root (no path),
a ``nustd.fs.tmp`` dir it inits first: nothing else could find it, so the
kernel and web take a root, a path or a term yielding one (eg the
ref a ``nustd.fs.tmp`` lambda hands, beside infra in one term). The kernel and web open the space the same way
(:mod:`.opening`) and meet only through the stores, the notifier (whose
redis also holds where web's tab sessions answer, :mod:`.session`) and
the uploads dir, named by :mod:`.layout`.

Each runs with local's mounts of the root and the data dir bound
(:func:`~.disk.entered`), and the files local keeps there, the locks
and the uploads dir, go through them (``nustd.fs``).
Every absolute path a driver hands on (a store's file, a log, the
notification server's dir, web's upload area) is asked of the data dir's
mount when the term runs. What leaves this process is made from those
values where it opens (``nu.Literal(factory=...)``): the cell workers'
context, the selectors, and the backend web's blob routes serve.

``infra``::

    the root              there, mounted read only; an older format, no data dir: refused
    the mount             local's, over the data dir
    the init check        refused when meta.json lacks "init": true
    the data dir          local's dirs, made where missing
    infra/infra.lock      one infra per space, or Refused
    infra/infra.log       this process's logging
    the notifier          served, watchdog on: it lives as long as this process
    body                  the body when given, else parked until cancelled

``kernel``, inside the shared brackets::

    path, telemetry       Space.info.path; the open told to telemetry
    worker pool           spare workers, each mounting the data dir and
                          binding the same stores, blobs and selectors
    selectors             web's .web entry (reading web's address from the
                          space's redis at every load) first, then the
                          assembly's, in order
    race                  the kernel's driver (reap, stamp, system planes,
                          loop, finally close), and the body when given

``web``, inside the shared brackets::

    uploads               the dir wiped: no tab of a web before outlives it
    session address       a free address picked for the tab sessions, set
                          in the space's redis, deleted when web stops
    race                  web's driver (Conn cleared, nav's old runs stopped,
                          wakes, server and nav), the plane opened on
                          when given, and the body when given

Closing runs the brackets the other way. The kernel's close ends what it
started and left live ``interrupted``; asks stay pending for the next one.

Nothing here runs at build: building a term touches no file. Evaluate it
under a ``if __name__ == "__main__"`` guard: workers are spawned and
re-import the main module.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nuspace.web
import nustd.fs
from nu.lang import UNSET, Unset
from nuspace import kernel as _kernel
from nuspace._telemetry.usage import opened
from nuspace.selector import ordered as _ordered
from nustd.redis import client as redis_client
from nustd.webbrowser import tab_opened

from ..blocks.logs import logged_to
from ..blocks.meta import resolve_root
from ..blocks.notifier import Answers, answering
from ..blocks.required import required
from ..blocks.workers import DEFAULT_NAME, DEFAULT_SPARES, worker_context, worker_pool
from . import binding
from .disk import entered, held, told
from .layout import (
    DATA,
    DIRS,
    INFRA_LOCK,
    INFRA_LOG,
    KERNEL_LOCK,
    KERNEL_LOG,
    REDIS_DIR,
    UPLOADS_DIR,
    WEB_LOCK,
    WEB_LOG,
)
from .opening import ROOTS, bracketed, fresh, path_set
from .plane import plane_of
from .session import ADDRESS, FreeAddress, recorded, web_selectors


if TYPE_CHECKING:
    from collections.abc import Mapping

    from nu.context import Provide
    from nuspace.selector import Entry
    from nuspace.specs import PlaneSpec
    from nustd.blob import BlobBackend
    from nustd.pathlib import PathLikeArg


__all__ = ["infra", "kernel", "web"]


def selectors_of(
    url: str, uploads: str, selectors: Mapping[str, Entry]
) -> tuple[tuple[str, Entry], ...]:
    """Every selector entry a local space's progs load with: each device type's first, then the assembly's.

    Local knows one device type, web: its ``.web`` entry reads web's
    session address from the space's redis at ``url`` at every load. Made
    where the kernel opens, from local's mount of the data dir.
    """
    return _ordered([web_selectors(url, uploads)], selectors)


def infra(path: PathLikeArg | Unset = UNSET, *, body: nu.Nu | Unset = UNSET) -> nu.Nu:
    """The space's infra in this process, run until ``body`` returns, or until cancelled without one.

    Infra is what the space runs on: in local, the notification server. It
    is served with nustd's keeper watching this process, so the server
    lives exactly as long as it: however this process ends, the server
    goes with it. A server that crashes its keeper starts again; one gone
    for good (a crash loop) ends infra with ``NotifierGone``, so a space
    never runs on deaf. It binds no store: it has nothing of its own to
    write. Logs to ``infra/infra.log``.

    Args:
        path: The space's root, initialized (``local.init``), or a term
            yielding it. Left out, a throwaway one, made and initialized
            here, removed at close.
        body: Nu run inside infra, eg the drivers. Infra stops when it
            returns. Left out, infra runs until cancelled.

    Raises:
        Refused: A space not initialized, another assembly's space, or
            infra of this space running already.
    """
    watched = answering(nu.Str(DATA.where(REDIS_DIR)) + "/redis.log")
    served = nu.With(
        nustd.fs.Lock(DATA / INFRA_LOCK, "infra"),
        logged_to(DATA.where(INFRA_LOG), "infra"),
        binding.served(),
        body=nu.Race(nu.Park() if body is UNSET else body, watched),
    )
    return fresh(path, lambda root: entered(root, told(DATA.mkdir(*DIRS) >> served)))


def workers_on(data: str, blobs: nu.Nu, selectors: tuple[tuple[str, Entry], ...] = ()) -> nu.Nu:
    """What a cell worker enters: local's mount of the data dir at ``data``, then :func:`worker_context`.

    Called where the kernel's pool opens, ``data`` the data dir's
    ``where()`` there, so the bracket shipped holds it as a plain value and
    every path under it is asked of the worker's own mount. ``selectors`` as
    :func:`selectors_of` made them there: a prog loads with them in any carrier.
    """
    return nu.With(
        nustd.fs.mount(data, tag=DATA, create=False),
        worker_context(binding.stores(ROOTS), blobs, selectors=selectors),
    )


def kernel(
    path: PathLikeArg,
    *,
    selectors: Mapping[str, Entry] | Unset = UNSET,
    spares: nu.IntArg = DEFAULT_SPARES,
    name: nu.StrArg = DEFAULT_NAME,
    blobs: Provide | Unset = UNSET,
    body: nu.Nu | Unset = UNSET,
) -> nu.Nu:
    """The space's kernel in this process, run until ``body`` returns, or until cancelled without one.

    See the module for the order. Infra must run on the space: the kernel
    publishes to its notification server, waiting up to :data:`INFRA_WAIT`
    seconds while infra's lock is held, and only :data:`GRACE` seconds
    while it is not. At a clean close (cancelled, or ``body`` returning)
    what the kernel started and left live is ended ``interrupted``. A space
    not initialized, of another store format, another assembly's, or one
    whose kernel runs elsewhere, is refused before anything is written.
    Logs to ``kernel/kernel.log``.

    Args:
        path: The space's root, initialized (``local.init``); its data in
            ``.nuspace/``. A path, or a term yielding one.
        selectors: The assembly's selector map (``{".gpu": (on_gpu,)}``), on
            top of the devices' own in declared order: the transforms a
            class gets when a prog loads (:mod:`nuspace.selector`). It
            reaches every carrier through cloudpickle. Left out, the devices' alone.
        spares: Idle workers to keep up.
        name: Process name prefix for workers.
        blobs: The blob store (``nuspace.Blobs``): a ``nustd.blob`` spec,
            eg ``nustd.blob.s3(nuspace.Blobs, bucket="models")``. Left out,
            plain files in ``.nuspace/store/blobs/`` (:func:`~.binding.blobs`).
        body: Nu run beside the kernel. The kernel closes when it returns.
            Left out, the kernel runs until cancelled.

    Raises:
        ValueError: A selector this version does not take (one class, ``.web``), at build.
        TypeError: An entry that is neither transforms nor a function, at build.
        Refused: A space not initialized, an older store format, another
            assembly's space, no infra running on it, or a kernel of this
            space running already.
    """
    own = {} if selectors is UNSET else dict(selectors)
    _ordered((), own)  # refused at build, not at open: selectors are code
    blobs = binding.blobs() if blobs is UNSET else blobs
    ordered = nu.Literal(
        factory=selectors_of,
        url=binding.redis_url(),
        uploads=DATA.where(UPLOADS_DIR),
        selectors=nu.Literal(own),
    )
    pool_init = nu.Literal(
        factory=workers_on, data=DATA.where(), blobs=nu.Literal(blobs), selectors=ordered
    )
    driver = _kernel.driver()
    running = nu.With(
        worker_pool(pool_init, name=name, spares=spares),
        _kernel.bound(ordered),
        body=driver if body is UNSET else nu.Race(driver, body),
    )
    return bracketed(
        resolve_root(path),
        locks=[(KERNEL_LOCK, "kernel")],
        log=(KERNEL_LOG, "kernel"),
        required=needs_infra(),
        blobs=blobs,
        body=path_set() >> opened() >> running,
    )


#: Seconds the kernel waits for infra whose lock is held but whose server is not up yet.
INFRA_WAIT = 30.0

#: Seconds an entry point looks again for what it requires starting beside it, not showing yet.
GRACE = 2.0


def needs_infra() -> nu.Nu:
    """Infra's notification server answering, or the kernel refused: start infra first."""
    return required(
        Answers(binding.redis_dir()),
        "infra of this space is not running: start it first",
        wait=INFRA_WAIT,
        waiting=held(DATA / INFRA_LOCK),
        grace=GRACE,
    )


def needs_kernel(wait: nu.FloatArg = GRACE) -> nu.Nu:
    """The kernel's lock held within ``wait`` seconds, or web refused: start the kernel first. A kernel up has infra up."""
    return required(
        held(DATA / KERNEL_LOCK),
        "the kernel of this space is not running: start it first",
        wait=wait,
    )


def opened_on(
    spec: PlaneSpec,
    *,
    browse: nu.BoolArg = False,
    host: nu.StrArg = "127.0.0.1",
    port: nu.IntArg = 8080,
) -> nu.Nu:
    """The plane of ``spec`` resolved or made, with ``browse`` a tab opened on it once web answers, then held.

    Args:
        spec: The plane's spec.
        browse: Open a tab on the plane once web at ``host:port`` answers.
        host: Where web binds.
        port: The port web binds.
    """
    # Web's own url, so the tab opens on the same encoded path a link would.
    from nuspace.web.ops.urls import Href

    def on(plane: nu.ObjectRef) -> nu.Nu:
        url = nu.Str("http://") + nu.str(host) + ":" + nu.str(port) + nu.Str(Href(plane, {}))
        return plane_of(spec, plane) >> nu.IfDo(browse, tab_opened(url, host, port)) >> nu.Park()

    return nu.let(on, plane="")


def web(
    path: PathLikeArg,
    *,
    extensions: nu.ListArg[str] | nu.NoneArg = None,
    host: nu.StrArg = "127.0.0.1",
    port: nu.IntArg = 8080,
    static: nu.StrArg | nu.NoneArg = "nuspace_ui",
    open_browser: nu.BoolArg = True,
    plane: PlaneSpec | nu.StrArg | Unset = UNSET,
    blobs: Provide | Unset = UNSET,
    blob_backend: BlobBackend | nu.Nu | Unset = UNSET,
    body: nu.Nu | Unset = UNSET,
    kernel_wait: nu.FloatArg = GRACE,
) -> nu.Nu:
    """The space's web in this process, served until ``body`` returns, or until cancelled without one.

    See the module for the order. A kernel must run on the space: web
    looks for its lock held, for up to ``kernel_wait`` seconds for one
    coming up, and is refused when there is none. A space not
    initialized, of another store format, another assembly's, or one whose
    web runs elsewhere, is refused before anything is written. Logs to
    ``devices/web/web.log``.

    Web's driver is one term, built here: the upload area's dir on the data
    dir's mount, the blob backend its routes serve and the session address
    picked for the tab sessions are values read when it runs.

    Args:
        path: The space's root, as :func:`kernel`.
        extensions: The installed packages whose extensions register, as
            :func:`kernel`: the viewer builds user programs from them.
        host: The interface web binds.
        port: The port web binds.
        static: The wheel shipping the browser bundle. None serves the
            socket alone, eg for a vite dev server.
        open_browser: Open a tab once web is up.
        plane: A plane spec, or its registered name (``nudemos.movies``), to
            open on: its newest plane, made from it when there is none, and
            the tab opens on it rather than on home. Not given, on home.
        blobs: The blob store, as :func:`kernel`. Both must bind the same.
        blob_backend: The backend web's blob routes serve, not open yet, or
            a term yielding one: the same store as ``blobs``, eg
            ``nustd.blob.S3Backend(bucket="models")``. Not given, plain files
            in ``.nuspace/store/blobs/`` (:func:`~.binding.blob_backend`),
            and needs ``blobs`` not given too.
        body: Nu run beside web. Web stops when it returns.
        kernel_wait: Seconds web looks for the kernel's lock before it is
            refused: :data:`GRACE` for a kernel started beside it.
            ``local.run`` starts both workers at once and gives its kernel
            longer, so web's term is in hand by the time the kernel is up.

    Raises:
        TypeError: ``blobs`` given without the ``blob_backend`` its routes serve.
        Missing: (at run) No plane spec of the name ``plane``.
        Refused: As :func:`kernel`, with web for the kernel; or no kernel
            running on the space.
    """
    if blobs is not UNSET and blob_backend is UNSET:
        msg = "local.web serves its blob routes over a backend: give blob_backend with blobs"
        raise TypeError(msg)
    blobs = binding.blobs() if blobs is UNSET else blobs
    blob_backend = binding.blob_backend() if blob_backend is UNSET else blob_backend
    beside = []
    if plane is not UNSET:
        beside.append(opened_on(plane, browse=open_browser, host=host, port=port))
    if body is not UNSET:
        beside.append(body)

    def served(address: nu.ObjectRef) -> nu.Nu:
        driver = nuspace.web.driver(
            extensions=extensions,
            host=host,
            port=port,
            static=static,
            # A plane opened on opens its own tab.
            open_browser=open_browser if plane is UNSET else False,
            log_level="warning",
            session_address=address,
            upload_root=DATA.where(UPLOADS_DIR),
            blobs=blob_backend,
        )
        running = nu.Race(driver, *beside) if beside else driver
        # Where the tabs answer, for the kernel's carriers: set while web runs, gone when it stops.
        return redis_client.connect(ADDRESS, binding.redis_url(), body=recorded(address, running))

    running = DATA.remove(UPLOADS_DIR, tree=True) >> nu.let(served, address=FreeAddress())
    return bracketed(
        resolve_root(path),
        locks=[(WEB_LOCK, "web")],
        log=(WEB_LOG, "web"),
        required=needs_kernel(kernel_wait),
        blobs=blobs,
        body=running,
    )
