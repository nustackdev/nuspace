"""local.run: infra held here, the kernel and web each in a worker of one ``nustd.pool`` mp pool, as one tree.

The run process holds infra itself (``local.infra``, its body the pool):
the notification server lives as long as run does. The kernel and web run
in two workers of one pool, so web can stop and start again (a crash, an
extension installed) while the kernel and every plane run it holds go on,
and a kernel that dies takes neither the server nor web with it. They
share nothing in memory: the stores, the notifier and local's files are
all they meet through.

Run is a plain tree: a ``nu.Race`` of two arms inside the pool inside
infra, each arm teleporting its driver's term to a fresh worker. A driver's
term is built with the tree, a lambda over the root, and the root goes along
as a Teleport arg: evaluated here (a path, or the ref a ``nustd.fs.tmp``
lambda hands over a throwaway root), shipped with the term, read in the
worker from the term's own frame. So a throwaway root, known only once its
dir is made, reaches both workers as the path it is. Building a term opens
nothing: whatever a driver holds (the uploads area, a server) is opened in
its worker, when the term runs there.

- **Start.** Infra's checks, lock and server here, then both arms at once,
  each in its worker: the kernel, and web, whose term waits there for the
  kernel to hold its lock (a kernel holding its lock has infra answering),
  or is refused after :data:`KERNEL_UP` seconds. So web's worker starts and
  readies its term while the kernel comes up, not after.
- **Ctrl+C**, or the term cancelled: both arms are cancelled, which
  cancels the drivers in their workers, and the pool closes, stopping both
  workers at once within :data:`GRACE` (its stop ladder: a polite stop,
  then SIGINT, SIGTERM, SIGKILL). Then infra closes here.
- **The tab**: opened here, once, beside web's first start (:func:`tab`),
  on the url web would have opened, a plane resolved or made here first.
  Web's term is built once and opens none: a restarted web is the same
  term, so it opens none either and keeps one session address (the tab
  reconnects on its own, the ``.web`` selector reads the same address).
- **Web ends**, however it ends: started again in a fresh worker through
  ``nu.Retry``, which takes every end for a failure (a clean one raises):
  :data:`RESTARTS` times at most, waiting :data:`DELAY` seconds doubled
  each time up to :data:`MAX_DELAY`. Past that, run stops, saying why.
  A web that served :data:`HEALTHY` seconds before it ended was not crash
  looping: its restarts start over, so a space that runs for weeks is
  not stopped by a web lost now and then. Refused (a web runs elsewhere)
  is what ``Retry`` never retries: run stops at once.
- **The kernel is lost** (its worker killed, a crash): started again in a
  fresh worker, as web is, and run goes on: the new kernel's reap ends what
  the lost one left live, the supervisor and nav ask again for what they
  keep up, web never noticed. A crash loop stops run, with its status.
- **The kernel ends** otherwise (cleanly, refused, interrupted, failed): the race
  is over, closing the pool stops web, and run ends with the kernel's
  status (:func:`ended`). Infra answers until then: the server never went
  with the kernel.
- **No path**: one throwaway root, made and initialized here before
  infra's init check (:func:`~.opening.fresh`); both workers use it, and it
  is removed once all is gone. Any other path must be initialized already
  (``local.init``): infra's init check refuses it.

What a driver starts in its own worker ends with it. The kernel's cell
workers lead their own process groups and each watches its parent, the
kernel's worker: gone, however it went, they end their groups themselves;
stopped politely, the kernel's own pool closes them first. Web holds no
workers: what nav runs, the kernel runs. All of it is the mp pool's
doing, nothing here.

The workers' stdout and stderr are this process's: web's server says where
it listens, the kernel what it reaps. This process only says how each
ended, on stderr, prefixed ``nuspace run:``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nustd.pool
import nustd.time
from nu.core.io import STDERR
from nu.lang import UNSET, Unset, wire
from nuspace.errors import Refused
from nuspace.kernel.records import error_text
from nustd.pool.pools import mp
from nustd.webbrowser import tab_opened

from ..blocks.meta import said
from ..blocks.required import required
from . import binding, drivers
from .disk import held
from .layout import DATA, KERNEL_LOCK, WEB_LOG
from .opening import ROOTS, fresh


if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from nu.context import Provide
    from nuspace.specs import PlaneSpec
    from nustd.pathlib import PathLikeArg


__all__ = ["GRACE", "HEALTHY", "REFUSED", "RESTARTS", "Served", "ended", "kept_up", "run"]


#: The status run ends with when a driver was refused: run does not try again.
REFUSED = 2

#: How many times run starts web again before it stops, and the waits between:
#: ``DELAY`` seconds before the first restart, doubled each time, at most ``MAX_DELAY``.
RESTARTS = 5
DELAY = 1.0
MAX_DELAY = 30.0

#: Seconds web serves before its end no longer counts toward a crash loop: past
#: it, the restarts start over.
HEALTHY = 60.0

#: Seconds the pool gives its workers to stop when it closes, polite first,
#: killed past it. The kernel's close ends what is live and stops its own
#: workers in this time.
GRACE = 30.0

#: Seconds web waits for the kernel to hold its lock before it is refused.
KERNEL_UP = 60.0

#: The pool's name, as each worker's title shows it, and the tag it binds under.
POOL_NAME = "nuspace-run"
POOL_TAG = "nuspace.local.run"

#: The pool run's workers are launched from.
POOL = mp.Pool(POOL_TAG)

#: The options each entry point takes, so ``run`` hands each its own.
KERNEL = frozenset({"selectors", "spares", "name", "blobs"})
WEB = frozenset({"extensions", "host", "port", "static", "open_browser", "blobs", "blob_backend"})


class Served(Exception):  # noqa: N818 - an end, not a fault
    """Web ended after serving :data:`HEALTHY` seconds: its message says how it ended."""


def say(*parts: object) -> nu.Nu:
    """One line on stderr: ``nuspace run: ...``."""
    return nu.Print(STDERR, "nuspace run: ", *parts, sep="")


def put(into: nu.Ref | Unset, code: object) -> nu.Nu:
    """``code`` written to ``into``; nothing when there is no ``into``."""
    return nu.Noop() if into is UNSET else into.set(code)


def in_worker(build: Callable[[nu.Nu], nu.Nu], root: nu.StrArg) -> nu.Nu:
    """The term ``build`` makes on ``root``, run in a fresh worker of the pool; its value or its error here.

    ``root`` is a Teleport arg: evaluated here, its path shipped with the
    term, which ``build`` makes on the ref the worker binds it to. A term
    built on the caller's ``root`` itself would read a frame the worker
    does not have (a throwaway root's ``nustd.fs.tmp`` lambda). The worker
    is stopped after, however the term ended: one gone already stops at once.
    """
    return nu.let(
        lambda w: nu.TryCatch(
            POOL.teleport(lambda root: build(root), w, root=root), finally_=POOL.stop(w)
        ),
        w=POOL.launch(),
    )


def _gone(exc: nu.Nu) -> nu.Nu:
    """A ``CarrierGone``'s exit code as a shell tells it: a signal ``n`` is ``128 + n``, unknown 1."""
    code = nu.GetAttr(exc, "exitcode")
    return nu.If(nu.Is(code, None), 1, nu.If(nu.Lt(code, 0), nu.Sub(128, code), code))


def ended(err: nu.Nu) -> nu.Tuple:
    """How a driver ended, from its error: ``(status, words)``, eg ``(137, "exited (137, crashed)")``.

    Refused is 2, ``was refused (...)``; interrupted 0 (a SIGINT ended its
    request, which the pool tells as ``Cancelled``); a gone worker its exit
    code; anything else 1, ``failed (Type: message)``.

    Args:
        err: What a catch or a ``Retry`` hook binds, a ``CaughtError``.
    """
    exc = nu.GetAttr(err, "exception")
    code, cause = _gone(exc), nu.GetAttr(exc, "cause")
    gone = said(
        "exited ({code}, {cause})", code=code, cause=nu.If(nu.Is(cause, None), "gone", cause)
    )
    return nu.Tuple(
        nu.If(
            nu.IsInstance(exc, Refused),
            nu.Tuple.of(REFUSED, said("was refused ({why})", why=nu.Str(err))),
            nu.If(
                nu.IsInstance(exc, nustd.pool.Cancelled),
                nu.Tuple.of(0, "was interrupted"),
                nu.If(
                    nu.IsInstance(exc, nustd.pool.CarrierGone),
                    nu.Tuple.of(code, gone),
                    nu.Tuple.of(1, said("failed ({error})", error=error_text(err))),
                ),
            ),
        )
    )


def stopping(who: str, err: nu.Nu, then: str, into: nu.Ref | Unset) -> nu.Nu:
    """``who`` ended as ``err`` tells, said with ``then`` after it, its status written to ``into``."""
    return nu.let(
        lambda e: say(who, nu.Tuple(e)[1], then) >> put(into, nu.Tuple(e)[0]), e=ended(err)
    )


def kept_up(
    once: nu.Nu,
    who: str,
    *,
    healthy: nu.FloatArg,
    delay: nu.FloatArg = DELAY,
    max_delay: nu.FloatArg = MAX_DELAY,
    errors: type[Exception] = Exception,
    excluded: tuple[type[Exception], ...] = (),
    gave_up: Callable[[nu.Nu, nu.Nu], nu.Nu],
) -> nu.Nu:
    """``once`` started again each time it fails as ``errors``, until it crash loops: then ``gave_up``.

    Two retries, one inside the other. The inner counts a crash loop:
    :data:`RESTARTS` restarts at most, waiting ``delay`` seconds doubled
    each time up to ``max_delay``, then ``gave_up(err, attempt)`` runs.
    A failure after ``once`` ran ``healthy`` seconds is not part of a loop:
    it leaves the inner as :class:`Served`, and the outer starts a fresh
    count, without end. Only ``errors`` is retried, ``excluded`` never: any
    other failure propagates at once. Each restart is said, ``who`` first.
    """

    def timed(began: nu.Nu) -> nu.Nu:
        served = nu.Ge(nu.Sub(nustd.time.monotonic(), began), healthy)

        def judged(err: nu.Nu) -> nu.Nu:
            exc = nu.GetAttr(err, "exception")
            kept = nu.And(nu.IsInstance(exc, errors), nu.Not(nu.IsInstance(exc, excluded)))
            fresh = nu.And(served, kept)
            return nu.IfDo(fresh, nu.Raise(ended(err)[1], exc_cls=Served)) >> nu.Raise(err)

        return nu.TryCatch(once, catch=judged)

    looping = nu.Retry(
        nu.let(timed, began=nustd.time.monotonic()),
        max_attempts=RESTARTS + 1,
        delay=delay,
        backoff=2.0,
        max_delay=max_delay,
        errors=errors,
        except_errors=(*excluded, Served),
        on_attempt_fail=lambda err, attempt: say(who, ended(err)[1], ", starting it again"),
        on_fail=gave_up,
    )
    return nu.Retry(
        looping,
        max_attempts=None,
        delay=delay,
        errors=Served,
        on_attempt_fail=lambda err, attempt: say(who, nu.Str(err), ", starting it again"),
    )


def kernel_arm(
    kernel: Callable[[nu.Nu], nu.Nu],
    root: nu.StrArg,
    into: nu.Ref | Unset,
    *,
    healthy: nu.FloatArg = HEALTHY,
    delay: nu.FloatArg = DELAY,
    max_delay: nu.FloatArg = MAX_DELAY,
) -> nu.Nu:
    """The kernel, its term built on ``root`` in its worker, started again when it fails; its end said and its status written to ``into``.

    A kernel lost (its worker killed, a crash) is started again in a fresh
    worker (:func:`kept_up`): its reap ends what the lost one left live,
    the supervisor and nav ask again for what they keep up, web goes on.
    Any other end stops run at once (no error, a refusal, an interrupt, a
    kernel that raised: a fresh worker would raise the same), and so does a
    crash loop, with the last failure's status.
    """
    lost = nustd.pool.CarrierGone

    def gave_up(err: nu.Nu, attempt: nu.Nu) -> nu.Nu:
        return stopping("the kernel ", err, f", {RESTARTS + 1} times, stopping web", into)

    once = in_worker(kernel, root) >> say("the kernel ended, stopping web") >> put(into, 0)
    kept = kept_up(
        once,
        "the kernel ",
        errors=lost,
        gave_up=gave_up,
        healthy=healthy,
        delay=delay,
        max_delay=max_delay,
    )
    return nu.TryCatch(kept, catch=lambda err: stopping("the kernel ", err, ", stopping web", into))


def web_arm(
    web: Callable[[nu.Nu], nu.Nu],
    root: nu.StrArg,
    beside: nu.Nu | Unset,
    into: nu.Ref | Unset,
    *,
    healthy: nu.FloatArg = HEALTHY,
    delay: nu.FloatArg = DELAY,
    max_delay: nu.FloatArg = MAX_DELAY,
) -> nu.Nu:
    """Web, its term built on ``root``, in a worker waiting there for the kernel, started again when it ends, ``beside`` with it once the kernel is up; a refusal or a give up written to ``into``.

    Every end of web is a failure to ``Retry``: one without an error
    raises once its worker is done. A refusal is excluded from what is
    retried and ends the arm. A restart ships only the root to its worker,
    nothing a hook caught. A crash loop stops run (:func:`kept_up`).
    """
    up = required(
        held(DATA / KERNEL_LOCK),
        f"the kernel did not come up within {KERNEL_UP:.0f} s",
        wait=KERNEL_UP,
    )

    def gave_up(err: nu.Nu, attempt: nu.Nu) -> nu.Nu:
        times = f", {RESTARTS + 1} times, stopping. See "
        return say("web ", ended(err)[1], times, DATA.where(WEB_LOG)) >> put(into, 1)

    once = in_worker(web, root) >> nu.Raise("ended on its own")
    restarted = kept_up(
        once,
        "web ",
        excluded=(Refused,),
        gave_up=gave_up,
        healthy=healthy,
        delay=delay,
        max_delay=max_delay,
    )
    return nu.TryCatch(
        restarted if beside is UNSET else nu.Race(restarted, up >> beside),
        catch=lambda err: stopping("web ", err, ", stopping the kernel", into),
        errors=Refused,
    )


def tab(
    plane: PlaneSpec | nu.StrArg | Unset,
    *,
    browse: nu.BoolArg,
    host: nu.StrArg,
    port: nu.IntArg,
    blobs: Provide | Unset,
) -> nu.Nu:
    """What runs beside web's restarts in this process, once: the tab web's first start would have opened, then held.

    The url is web's own: its server's on home, ``/p/<plane>`` on a plane.
    A plane is resolved or made here, once, with the stores bound (as
    ``local.open`` binds them), so every web start serves the same one.
    With no plane and ``browse`` false, it only holds.
    """
    if plane is not UNSET:
        blobs = binding.blobs() if blobs is UNSET else blobs
        on = drivers.opened_on(plane, browse=browse, host=host, port=port)
        return nu.With(binding.stores(ROOTS), blobs, body=on)
    # As the server says where it runs: localhost for a loopback or any interface.
    loopback = nu.List.of("0.0.0.0", "127.0.0.1").contains(host)  # noqa: S104
    url = nu.Str("http://") + nu.Str(nu.If(loopback, "localhost", host)) + ":" + nu.str(port)
    return nu.IfDo(browse, tab_opened(url, host, port)) >> nu.Park()


def pickled(what: str, options: Mapping[str, object]) -> Mapping[str, object]:
    """``options``, checked to pickle: the entry point's term carries them to its worker.

    Checked here, when run is built, so a bad option is told at once rather
    than when infra is up and the teleport fails.

    Raises:
        TypeError: An option does not pickle.
    """
    try:
        wire.dumps(dict(options))
    except Exception as e:  # whatever cloudpickle raises
        msg = (
            f"local.run hands the {what} its options in another process, and they must pickle: {e}"
        )
        raise TypeError(msg) from None
    return options


def run(
    path: PathLikeArg | Unset = UNSET,
    *,
    into: nu.Ref | Unset = UNSET,
    plane: PlaneSpec | nu.StrArg | Unset = UNSET,
    **options: object,
) -> nu.Nu:
    """The space at ``path``: infra in this process, its kernel and its web in two workers of one pool.

    See the module for what happens when either stops. Yields nothing: the
    status lands in ``into``, nothing at a Ctrl+C.

    Args:
        path: The space's root, initialized (``local.init``), or a term
            yielding it, eg the ref a ``nustd.fs.tmp`` lambda hands: each
            worker gets its value as a Teleport arg. Left out, a
            throwaway one, made and initialized here, removed at the end.
        into: Where run's status is written, eg an ``nu.IntRef`` slot the
            caller binds and reads after: the kernel's, or 2 when web was
            refused, 1 when web ended too often. Left out, recorded nowhere.
        plane: A plane spec, or its registered name, the tab opens on (see
            ``local.web``). Resolved or made here once, beside web's first
            start (:func:`tab`); a name looked up then.
        **options: ``local.kernel``'s and ``local.web``'s options, each
            handed to the entry point that takes it (``extensions`` and
            ``blobs`` to both), pickled to its worker: they must pickle.

    Raises:
        TypeError: An option neither entry point takes, or one that does not pickle.
        Missing: (at run) No plane spec of the name ``plane``.
        Refused: A space not initialized, or infra of this space running
            already (at run).
    """
    unknown = set(options) - KERNEL - WEB
    if unknown:
        msg = f"local.run got options no entry point takes: {', '.join(sorted(unknown))}"
        raise TypeError(msg)
    kernel = pickled("kernel", {k: v for k, v in options.items() if k in KERNEL})
    web = pickled("web", {k: v for k, v in options.items() if k in WEB})
    beside = tab(
        plane,
        browse=web.get("open_browser", True),
        host=web.get("host", "127.0.0.1"),
        port=web.get("port", 8080),
        blobs=web.get("blobs", UNSET),
    )

    def on(root: nu.StrArg) -> nu.Nu:
        race = nu.Race(
            kernel_arm(lambda r: drivers.kernel(r, **kernel), root, into),
            web_arm(
                lambda r: drivers.web(
                    r, **{**web, "open_browser": False, "kernel_wait": KERNEL_UP}
                ),
                root,
                beside,
                into,
            ),
        )
        pooled = mp.pool(name=POOL_NAME, grace=GRACE, tags=(POOL_TAG,), body=race)
        return drivers.infra(root, body=pooled)

    return fresh(path, on)
