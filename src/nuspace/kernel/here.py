"""Where a body runs: :class:`Here`, its reads, :func:`inside`, and the ``at`` bridge.

``cell_body`` binds :class:`Here` with ``let`` around every run and exec.
Outside one (a service, the CLI, a plain script) nothing is bound, and a
read of it raises ``LookupError``. :func:`inside` binds one, for tests.

``at`` is a bridge: the old ``nuspace.at`` spelling built on
:class:`~nuspace.cell.CellRef`, so its call sites keep working until they
move to CellRef. Relative paths start at the running cell, as reached.
"""

from __future__ import annotations

import nu
import nustd.kv
from nu.lang import UNSET, Unset
from nuspace.cell import CellRef
from nuspace.cell.path import tokens
from nuspace.ops.run import chain_term
from nuspace.utils.tree import chain_of


__all__ = ["Here", "at", "here_container", "here_id", "inside"]


class Here(nu.Shape):
    """Where a body runs: the position ``cell_body`` binds with ``let`` around every run and exec.

    ``cell`` is the chain of node ids from root to the cell running (the
    last is its node), so relative paths and ``..`` follow the way it was
    reached. ``run`` is the kernel run it executes under: with the chain
    and the exec's restart token, the agent engine's ownership nonce.
    ``env`` is the env it runs with, what its children inherit (a parent
    may override part). No parent slot: the chain gives the place. Read
    outside a run, it raises ``LookupError``: no frame is bound.
    """

    cell = nu.ListRef.slot(str)
    run = nu.StrRef.slot()
    env = nu.DictRef.slot(object)


def here_id() -> nu.Str:
    """The running cell's node id: the last of :attr:`Here.cell`. A read of the frame."""
    return nu.Str(nu.List(Here.cell)[-1])


def here_container() -> nu.Str:
    """The plane the running cell was reached through, ``""`` for root. A read of the frame."""
    ids = nu.List(Here.cell)
    return nu.Str(nu.If(nu.Int(nu.Len(ids)) > 1, ids[-2], ""))


def inside(
    term: nu.Nu,
    *,
    cell: CellRef | nu.ListArg[str] | nu.StrArg,
    run: nu.StrArg = "",
    env: nu.DictArg[str, object] | Unset = UNSET,
) -> nu.Nu:
    """``term`` run as if inside a run of ``cell``: :class:`Here` bound around it.

    What ``cell_body`` does around every run and exec, and what a test does
    to run a cell's program, so relative paths resolve::

        inside(nuspace.atomic(step), cell=("root", p, c))
        inside(step, cell=c)        # an id: its canonical chain

    ``.`` is the cell, ``..`` the plane it was reached through. ``env``
    absent is an empty one.
    """
    if isinstance(cell, CellRef):
        chain: object = nustd.kv.atomic(chain_term(cell))
    else:
        # An id's chain is read in a snapshot of its own: the term inside brackets its own access.
        given = nu.IsInstance(cell, nu.Literal((list, tuple)))
        chain = nu.If(given, nu.ToList(cell), nustd.kv.atomic(chain_of(cell)))
    held = nu.Dict.create() if env is UNSET else env
    return nu.let(Here, term, cell=chain, run=run, env=held)


class _At:
    """``nuspace.at``, a bridge to :class:`~nuspace.cell.CellRef`.

    - ``at("/a/b")``, ``at("~id/x")``: ``CellRef.of(path)``, anywhere.
    - ``at(".")``, ``at("../x")``, a term: the running cell as reached
      (:attr:`Here.cell`, an entry segment), then the path. Needs a run.
    - ``at.id(x)``: ``CellRef.of("~", x)``.

    A literal path the grammar refuses raises ``ValueError`` here, at build.
    Goes away once the call sites move to CellRef.
    """

    __slots__ = ()

    def __call__(self, path: str | nu.Nu) -> CellRef:
        """The cell at ``path``, a relative one from the running cell."""
        if isinstance(path, str):
            tokens([path])
            if path.startswith(("/", "~")):
                return CellRef.of(path)
        return CellRef.of(Here.cell, path)

    def id(self, id: nu.StrArg) -> CellRef:
        """The cell with this id, through its canonical parent."""
        return CellRef.of("~", id)

    def __repr__(self) -> str:
        return "nuspace.at"


#: The bridge: ``at(path)`` and ``at.id(x)`` give a :class:`~nuspace.cell.CellRef`.
at = _At()
