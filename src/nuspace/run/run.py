"""``run``: a cell is read, a source is made, a program is built, and it is evaluated."""

from __future__ import annotations

import nu
import nustd.kv as kv
from nuspace.cell import Cell, known
from nuspace.errors import Unbuildable

from .here import Here
from .unbuildable import NO_STREAM, CellName, DoesNotBuild


__all__ = ["run"]


class _CellData(nu.Shape):
    """What is read of a cell to run it."""

    id = nu.StrRef.slot()
    #: ``None`` when it is detached.
    path = nu.StrRef.slot()
    #: The id of its Spec.
    spec = nu.StrRef.slot()
    #: Python source that sets ``args``.
    args = nu.StrRef.slot()


class _Run(nu.Shape):
    """What one run holds: its cell, as it was read when the run began."""

    cell = nu.ShapeRef.slot(_CellData)


def _read(id: nu.Ref) -> nu.Nu:
    """The cell ``id`` as :class:`_CellData`. Refused when it has no content."""
    cell = Cell(id)
    path = cell.path().fallback(None)
    return nu.Require(
        cell.spec.is_null().not_(),
        nu.Dict.of(id=id, path=path, spec=cell.spec, args=cell.args),
        CellName(id, path),
        " has no content",
        exc_cls=Unbuildable,
    )


#: Comes after the args, so their lines keep their numbers. Its names are ones no args use.
_ENDING = """

from nuspace.run.join import join as _nuspace_join


def _nuspace_program(spec):
    return _nuspace_join(spec, args)
"""


@nu.host
def _SourceText(args: str) -> str:  # noqa: N802
    """The args and the ending. Args that are empty, comments aside, are ``{}``."""
    empty = all(line.lstrip()[:1] in ("", "#") for line in args.splitlines())
    return args + ("\nargs = {}" if empty else "") + _ENDING


def run(cell: nu.StrArg) -> nu.Nu:
    """Run a cell: build its program and evaluate it here, as a part of the program around it.

    ::

        run(Cell.from_path("/team/helper"))
        nu.TryCatch(run(helper), catch=lambda error: nu.print("helper failed:", error))

    The program is built from the content the cell has now, by the Spec that is
    installed, whatever version the cell names. New content reaches the next
    run. It is built in this process, or in the ``nu.meta.PyBrace`` around it.

    It sees what is bound around it, and :class:`~nuspace.Here`. One that waits
    needs ``nu.arun``, and one that blocks holds up the event loop it is on.

    Don't put it in an ``atomic``: that one stays open, and keeps other writers
    out, until the program ends. To run several at once use ``nu.ParallelAsync``
    or ``nu.ParallelThreaded``, as ``|`` takes no program that is built on the way.

    Args:
        cell: The cell. It may be detached.

    Yields:
        What the program yields.

    Raises:
        Missing: No such cell.
        Unbuildable: It has no content, or its content gives no program. Then
            nu's error is its cause, with a traceback in ``diagnostic``
            when the args or the body raised.
        RuntimeError: It waits, and this is a sync run.
        Exception: Whatever the program raises, as it is.
    """
    read = kv.atomic(nu.let(_read, id=known(cell)))

    held = _Run.cell
    source = nu.MSource(_SourceText(held.args))
    built = (
        source.construct(
            entry="_nuspace_program",
            scope={"spec": held.spec},
            filename=nu.Str("<args of ") + held.id + ">",
        )
        .compile()
        .validate()
        .validate(NO_STREAM)
    )
    name = CellName(held.id, held.path)
    program = nu.MProgram(
        nu.TryCatch(built, catch=lambda error: DoesNotBuild(error, name, held.spec, held.args))
    )
    evaluated = nu.let(Here, program.eval(), cell=held.id, path=held.path)

    return nu.let(_Run, evaluated, cell=read)
