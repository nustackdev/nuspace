"""Reap: as a kernel starts, whatever an earlier kernel started and left live was left by a crash.

The first step of the kernel's driver, before the dispatcher folds over
the live indexes: it trusts them, so they must say the truth first. A
kernel that closes cleanly ends what it started itself (:mod:`.close`), so
a started run still listed live belongs to a kernel that crashed. Each is
ended ``lost`` with a warning on stderr, its live execs with it, and its
carrier, if its process is still that one, killed by handle.

Reaping goes through pool handles with the kernel's own kind-to-pool map
(:data:`REAPERS`): the pool protocol never knows its pools. A carrier of a
crashed kernel usually went with it (an mp carrier watches its parent and
ends itself), so the kill by handle is the safety net.

Only what a kernel started is a leftover (:func:`.records.end_started`). A
run asked for and never started (by nav, by an ``open``, by ``/.init``) is
an ask: it stays live and pending, and this kernel starts it.

Walks the live indexes only, never history: O(what was live). Never blocks
a start: should the warnings or the kills fail, that is reported and the
ends go on; should the ends fail (indexes a crash left half written), the
failure is reported and ``live`` is erased and made again, empty, the
records left as they are. That fallback drops the pending asks from
``live`` too: their rows stay, never started and never ended.
"""

from __future__ import annotations

import nu
from nu.core.io import STDERR
from nuspace.ops.brackets import atomic
from nuspace.shapes import EXIT_LOST, Space
from nustd.functools import reduce
from nustd.pool.pools import mp

from .interactions import ErrorText
from .live import init_live
from .records import end_started, live_runs, started


__all__ = ["LEFT_OVER", "REAPERS", "reap"]


#: The error a reaped run is ended with.
LEFT_OVER = "Left live by a kernel that is gone, reaped at its next start"

#: The kernel's kind-to-pool map: a carrier handle's ``kind`` to the pool that kills it by handle.
REAPERS: dict[str, object] = {mp.Pool.kind: mp.Pool()}

_live = Space.run_indexes.live


def _warn(*parts: object) -> nu.Nu:
    """One line on stderr: ``nuspace reap: ...``."""
    return nu.Print(STDERR, "nuspace reap: ", *parts, sep="")


def _warnings() -> nu.Nu:
    """A line per started leftover run, read before anything ends."""
    runs = Space.runs
    return nu.ForEachDo(
        live_runs(),
        lambda r: nu.IfDo(
            started(nu.Str(r)),
            _warn(
                "run ",
                r,
                " of cell ",
                nu.List(runs[nu.Str(r)].cell.fallback(["?"]))[-1],
                " was left live, ending it lost",
            ),
        ),
    )


def _kill(handle: nu.Nu) -> nu.Nu:
    """Kill a carrier by handle through the pool its kind names; an unknown kind is nothing."""
    kind = nu.Dict(handle).get_item("kind", "")
    kills = [nu.IfDo(kind == k, pool.kill(handle)) for k, pool in REAPERS.items()]  # type: ignore[attr-defined]
    return nu.Sequential(*kills)


def _handles() -> nu.Nu:
    """The carrier handles of the started leftover runs, as a list. A read."""
    runs = Space.runs
    return reduce(
        lambda held, r: nu.If(
            started(nu.Str(r)),
            nu.List(held) + nu.List.of(runs[nu.Str(r)].carrier.fallback({})),
            held,
        ),
        live_runs(),
        nu.Literal([]),
    )


def _carriers() -> nu.Nu:
    """The carriers of the started leftover runs, killed by handle where still that process."""
    return nu.ForEachDo(atomic(_handles()), lambda h: _kill(h))


def _clear() -> nu.Nu:
    """``run_indexes.live`` erased and made again, empty. Bare. The fallback only."""
    return _live.erase() >> Space.run_indexes.live_by_node.erase() >> init_live()


def reap() -> nu.Nu:
    """End what an earlier kernel started and left live, lost, with a warning. Asks stay pending.

    Three steps: the warnings, read in a snapshot; the carriers killed by
    handle; then one commit. Each catches its own raise, so none blocks the
    start. Cost: O(what was live).
    """

    def unlisted(err: nu.Nu) -> nu.Nu:
        return _warn("could not list the leftovers: ", ErrorText(err))

    def unkilled(err: nu.Nu) -> nu.Nu:
        return _warn("could not kill the leftovers' carriers: ", ErrorText(err))

    def cleared(err: nu.Nu) -> nu.Nu:
        why = ErrorText(err)
        return _warn("could not end the leftovers, clearing live only: ", why) >> atomic(_clear())

    warned = nu.TryCatch(atomic(_warnings()), catch=unlisted)
    killed = nu.TryCatch(_carriers(), catch=unkilled)
    ended = nu.TryCatch(atomic(end_started(EXIT_LOST, LEFT_OVER)), catch=cleared)
    return warned >> killed >> ended
