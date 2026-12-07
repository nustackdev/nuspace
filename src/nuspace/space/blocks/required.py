"""A requirement: what an entry point needs running before it starts, or a refusal saying what to start.

The layers of a space assume the ones under them and never check: a
driver fails as it fails when what it runs on goes. So the check lives in
the entry point, once, before anything else: the kernel's needs infra
answering, web's needs a kernel running. :func:`required` is that check as
flow, a step to put before the body (``required(...) >> body``). A plain
refusal, a condition and what it says, is ``nu.RaiseIf``.

A requirement may be coming up beside the entry point, eg two shells
started at once, or ``local.run`` starting web as soon as its kernel
worker is launched. So it
looks again for a moment before it refuses: a short ``grace`` always,
and up to ``wait`` seconds while ``waiting`` says it is on its way (a lock
held, its server not up yet). Async only, as every entry point runs.
"""

from __future__ import annotations

import nu
from nu.lang import UNSET, Unset
from nuspace.errors import Refused


__all__ = ["EVERY", "required"]


#: How often a requirement looks again while it waits.
EVERY = 0.05


def looking(seconds: nu.FloatArg, cond: nu.Nu) -> nu.Nu:
    """Look again every :data:`EVERY` seconds while ``cond`` holds, for ``seconds`` at most."""
    return nu.Timeout(seconds, nu.WhileDo(cond, nu.Delay(EVERY)), on_timeout=nu.Noop())


def required(
    check: nu.Nu,
    refusal: nu.StrArg,
    *,
    wait: nu.FloatArg = 10.0,
    waiting: nu.Nu | Unset = UNSET,
    grace: nu.FloatArg = 0.0,
) -> nu.Nu:
    """``check`` holding now, or within ``wait`` seconds, else a refusal. Yields nothing.

    It looks again while less than ``grace`` seconds have passed, or less
    than ``wait`` and ``waiting`` holds.

    Args:
        check: A query: whether the requirement holds now.
        refusal: What a refusal says, eg ``"infra of this space is not
            running: start it first"``.
        wait: Seconds to wait at most.
        waiting: A query: whether what is required is on its way, asked at
            each look. Left out, it waits the whole ``wait``.
        grace: Seconds to look again whatever ``waiting`` says: for what is
            required starting beside this, not showing it yet.

    Raises:
        Refused: (at run) ``check`` did not hold in time.
    """
    missing = nu.Not(check)
    if waiting is UNSET:
        looks = looking(wait, missing)
    else:
        # The grace first, at most the whole wait, then the rest of the wait.
        looks = nu.let(
            lambda first: (
                looking(first, missing) >> looking(nu.Float(wait) - first, nu.And(missing, waiting))
            ),
            first=nu.If(nu.Float(grace) < wait, grace, wait),
        )
    return looks >> nu.RaiseIf(missing, refusal, exc_cls=Refused)
