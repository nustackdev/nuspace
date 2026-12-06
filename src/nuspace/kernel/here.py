"""Where a body runs: :class:`Here`, its reads, and :func:`inside`.

``cell_body`` binds :class:`Here` with ``let`` around every run and exec.
Outside one (a service, the CLI, a plain script) nothing is bound, and a
read of it raises ``LookupError``. :func:`inside` binds one, for tests.

A body reaches its own cell as ``Cell.from_entry(Here.cell)``, the entry it was
reached through; relative paths are arithmetic on it
(``Cell.from_entry(Here.cell) / "../notes"``).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nustd.kv
from nu.lang import UNSET, Unset
from nuspace.ops.run import chain_term


if TYPE_CHECKING:
    from nuspace.cell import Cell


__all__ = ["Here", "here_container", "here_id", "inside"]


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
    cell: Cell,
    run: nu.StrArg = "",
    env: nu.DictArg[str, object] | Unset = UNSET,
) -> nu.Nu:
    """``term`` run as if inside a run of ``cell``: :class:`Here` bound around it.

    What ``cell_body`` does around every run and exec, and what a test does
    to run a cell's program, so relative paths resolve::

        inside(nuspace.atomic(step), cell=Cell.from_entry(["root", p, c]))
        inside(step, cell=Cell.from_id(c))     # its canonical chain

    The chain is the one through the entry ``cell`` reaches, read in a
    snapshot of its own. ``.`` is the cell, ``..`` the plane it was reached
    through. ``env`` absent is an empty one.

    Raises:
        Missing: When it runs: nothing at ``cell``.
    """
    chain = nustd.kv.atomic(chain_term(cell))
    held = nu.Dict.create() if env is UNSET else env
    return nu.let(Here, term, cell=chain, run=run, env=held)
