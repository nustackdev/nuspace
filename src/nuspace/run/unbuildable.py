"""When a cell gives no program: the law that is ours, and the error that says why."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

import nu
from nu.lang import Law
from nu.lang.laws.cardinality import yields_stream
from nu.meta import ConstructionError
from nuspace.errors import Unbuildable


if TYPE_CHECKING:
    from nu.core.errors.policies import CaughtError


__all__ = ["NO_STREAM", "CellName", "DoesNotBuild"]


#: A program yields one value or none. ``run`` hands on a stream unpulled, so it would do nothing.
NO_STREAM = Law(
    "no_stream",
    scope=yields_stream,
    holds=lambda _, path: path != (),
    message="the program is a stream, and nothing pulls it: use nu.ForEachDo or nu.Collect",
)


@nu.host
def CellName(id: str, path: str | None) -> str:  # noqa: N802
    """What an error calls a cell: by its path and id, or by its id when it is detached."""
    return f"cell {path} ({id})" if path else f"cell {id}"


def _reason(error: Exception, args: str) -> str:
    """Why nu could not build the program, with the line when that is one of ``args``."""
    if not isinstance(error, ConstructionError):
        return f"{type(error).__name__}: {error}"
    reason, line = error.diagnostic.message, error.diagnostic.lineno
    # The entry point is a function of ours, which only calls the Spec.
    reason = re.sub(r"^entry point '\w+' raised: ", "", reason)
    reason = re.sub(r"^entry point '\w+'", "the Spec", reason)
    in_args = line is not None and line <= args.count("\n") + 1
    return f"{reason} (args, line {line})" if in_args else reason


@nu.host
def DoesNotBuild(error: CaughtError, cell: str, spec: str, args: str) -> None:  # noqa: N802
    """Raise :class:`Unbuildable` for ``error``, which is its cause."""
    msg = f"{cell} does not build from {spec}: {_reason(error.exception, args)}"
    raise Unbuildable(msg) from error.exception
