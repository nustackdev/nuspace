"""``end``: write down that a run ended, and how."""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nustd.kv as kv
import nustd.time
from nu.lang import UNSET, Unset
from nuspace.cell.ops.rules import given
from nuspace.errors import Refused
from nuspace.run.record import known
from nuspace.store import EXITS, Space


if TYPE_CHECKING:
    from nu.lang import NoneArg


__all__ = ["end"]


class _Args(nu.Shape):
    """What ``end`` was given, each read once."""

    run = nu.StrRef.slot()
    # Anything until it is checked.
    exit = nu.ObjectRef.slot()
    error = nu.ObjectRef.slot()


@nu.host
def _Exit(exit: object) -> str:  # noqa: N802
    if exit not in EXITS:
        msg = f"a run ends {', '.join(EXITS)}, not {exit!r}"
        raise Refused(msg)
    return exit


@nu.host
def _Error(error: object, exit: str) -> str:  # noqa: N802
    if not isinstance(error, str):
        msg = f"the error is of type {type(error).__name__}, not a text"
        raise Refused(msg)
    if exit != "failed":
        msg = f"a run that ends {exit} has no error"
        raise Refused(msg)
    return error


def end(run: nu.StrArg, exit: nu.StrArg, *, error: nu.StrArg | NoneArg | Unset = UNSET) -> nu.Nu:
    """Write down that a run ended. Once.

    Args:
        run: The run.
        exit: ``ok``, ``failed`` or ``cancelled``.
        error: What went wrong, a short text. Only for ``failed``. ``None`` for nothing to say.

    Raises:
        Missing: No such run.
        Refused: It has ended, ``exit`` is none of the three, or ``error`` is
            not a text or comes with another exit.
    """
    record = Space.runs[_Args.run]
    ended = (
        nu.Reject(record.ended_at.exists(), "run ", _Args.run, " has ended", exc_cls=Refused)
        >> record.exit.set(_Exit(_Args.exit))
        >> nu.IfDo(_Args.error.is_(None).not_(), record.error.set(_Error(_Args.error, _Args.exit)))
        >> record.ended_at.set(nustd.time.time())
    )
    values = given(exit=exit, error=None if error is UNSET else error)
    return kv.atomic(nu.let(_Args, ended, run=known(run), **values))
