"""One open slot, live: its node, the space store's rows for its plane and trail, its frames. Host only.

A slot is a record (``Conn.connections[sid].slots[slot]``), and this arm
is everything the device says about it, on its node at ``shell/slots/<slot>``
(:mod:`nuspace.web.refs.slot`) and in the tab's space store
(:mod:`nuspace.web.refs.space`). It never draws the plane: the plane's prog
does, through its PlaneRef. It holds no plane logic.

- **head**: ``set_slot {plane, trail}`` and the rows of the plane and the
  planes above it (``set_nodes``), shipped again when the chain to root
  moves (a rename, a removal, a move above) or one of their icons, or the
  plane's classes (which viewer draws it) or kind (a plane landing after its
  slot opened). Each ships only when it differs from the last.
- **run**: ``set_run``, the run whose drawing the slot shows, as nav
  moves it (``Slot.run``), once a kernel started it: the browser shows
  that run's subtree of ``shell/ui/<slot>`` and drops the others.
- **fallback**: why the slot shows no plane body (``set_fallback``), or
  none: ``absent`` for no plane or a removed one; for a slot the plane draws,
  ``failed`` when its run ended failed, with the error. Followed as the
  slot's run changes. ``silent`` (the run is live and no PlaneRef came) and
  ``protocol`` are the browser's to say: whether a PlaneRef landed, and
  what it speaks, is its tree's, and worker frames pass the device untouched.
- **explorer**: :mod:`.explorer`, while the explorer draws the slot.
- **frames**: :mod:`.cellframe`, one arm per id the browser shows of the plane.

Its first write mounts the node, and the arm erases it on its way out,
however it goes, so a closed slot leaves nothing behind.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nuspace
from nuspace.cell import Cell
from nuspace.ops.brackets import atomic
from nuspace.shapes import EXIT_FAILED, EXIT_LOST, Space
from nuspace.utils.tree import parent_of
from nuspace.utils.watch import follow_chain

from ..ops import viewer_of
from ..ops.info import chain_or_none, node_row, trail
from ..refs.slot import FALLBACK_ABSENT, FALLBACK_FAILED, slot_ref
from ..shapes import VIEWER_PLANE, Conn
from .cellframe import cellframes
from .explorer import explorer_feed


if TYPE_CHECKING:
    from nustd.ui.core import Ref

    from ..refs.slot import SlotRef
    from ..refs.space import SpaceRef
    from ._arms import Arms


__all__ = ["fallback_of", "slot_arm"]


def _there(plane: nu.StrArg) -> nu.Bool:
    """Whether ``plane`` is a plane in the space: a node of kind plane, every entry above it live."""
    kind = Space.nodes[plane].kind.fallback("") == "plane"
    return nuspace.cell.exists(Cell.from_id(plane)).and_(kind)


def fallback_of(sid: nu.StrArg, slot: nu.StrArg, plane: nu.StrArg) -> nu.Dict:
    """Why slot ``slot`` shows no plane body, ``{reason, error}``, ``reason`` ``""`` for none. Bare read.

    ``absent`` for no plane by that id or a removed one, whatever the
    viewer. For a slot the plane draws (:func:`~nuspace.web.ops.viewer_of`):
    ``failed`` when the slot's run ended failed (or its kernel died under
    it), with the run's error. An explorer slot runs nothing and draws
    whatever the plane holds. Never ``silent``: the browser says it, from
    its own tree. Cost: O(depth).
    """
    held = Conn.connections[sid].slots[slot]
    run = nu.Str(held.run.fallback(""))
    pr = Space.runs[run]
    known = nu.Bool(nu.If(run == "", False, Space.runs.contains(run)))
    exit_ = nu.Str(pr.exit.fallback(""))
    ended = nu.Bool(nu.If(known, pr.ended_at.exists(), False))
    failed = ended.and_((exit_ == EXIT_FAILED).or_(exit_ == EXIT_LOST))
    drawn = viewer_of(plane, held.viewer.fallback("")) == VIEWER_PLANE
    reason = nu.If(
        _there(plane).not_(),
        FALLBACK_ABSENT,
        nu.If(drawn.and_(failed), FALLBACK_FAILED, ""),
    )
    error = nu.If(nu.Str(reason) == FALLBACK_FAILED, pr.error.fallback(""), "")
    return nu.Dict.of(reason=reason, error=error)


def _chain_watch(plane: nu.Str) -> nu.Nu:
    """What moves a slot's head beside its chain: the plane's own slots, and the icons above it."""
    row = Space.nodes[plane]
    return nu.OnAny(
        row.icon.on_change(),
        row.classes.on_change(),
        row.kind.on_change(),
        row.system.on_change(),
        nu.OnAnyEach(chain_or_none(plane), lambda n: Space.nodes[nu.Str(n)].icon.on_change()),
    )


def _head(arms: Arms, node: SlotRef, space: SpaceRef, plane: nu.Str) -> nu.Nu:
    """The slot's plane and trail, and their rows in the space store, shipped as they move.

    ``set_slot`` when the trail's ids differ from the last shipped,
    ``set_nodes`` with only the rows that differ: a rename above reships
    that one row, never the slot.
    """

    def passes(head: nu.ObjectRef, rows: nu.ObjectRef) -> nu.Nu:
        def read(now_head: nu.ObjectRef, now_rows: nu.ObjectRef) -> nu.Nu:
            above = trail(plane)
            shown = nu.If(_there(plane), above + nu.List.of(plane), above)
            listed = nu.List(shown).iter().map(lambda p: node_row(nu.Str(p), parent_of(p)))
            got = atomic(now_head.set(above) >> now_rows.set(listed.to_list()))
            was = nu.Dict(rows)
            fresh = nu.List(
                nu.List(now_rows)
                .iter()
                .filter(lambda r: nu.Dict(r) != was.get_item(nu.Dict(r)["id"], None))
                .to_list()
            )
            by_id = nu.List(now_rows).iter().map(lambda r: nu.List.of(nu.Dict(r)["id"], r))
            heads = nu.IfDo(
                nu.Object(now_head) != nu.Object(head),
                node.set_slot(plane, nu.List(now_head)) >> head.set(nu.Object(now_head)),
            )
            stored = nu.IfDo(
                fresh.len() > 0,
                space.set_nodes(fresh) >> rows.set(nu.dict(by_id.to_list())),
            )
            return got >> stored >> heads

        body = arms.guard(nu.let(read, now_head=None, now_rows=None), "head")
        return follow_chain(chain_or_none(plane), body, also=_chain_watch(plane))

    return arms.kept(nu.let(passes, head=None, rows=nu.Dict.create()), "head")


def _fallback(arms: Arms, node: SlotRef, sid: nu.StrArg, slot: nu.Str, plane: nu.Str) -> nu.Nu:
    """The slot's run and fallback, shipped as they move: followed through the slot's run and the plane's chain.

    Each run the slot follows is named first (``set_run``), then its fallback
    follows. A run is named once a kernel started it, or it ended: a run
    still waiting for its carrier draws nothing yet, and the browser times
    a named run's first paint (``silent``). ``""`` and a run with no row
    are named at once.
    """
    held = Conn.connections[sid].slots[slot]
    row = Space.nodes[plane]

    def named(run: nu.Str) -> nu.Nu:
        ex = Space.runs[run]
        known = nu.Bool(nu.If(run == "", False, Space.runs.contains(run)))
        up = nu.Bool(nu.If(known, ex.started_at.exists().or_(ex.ended_at.exists()), True))
        moved = nu.OnAny(ex.started_at.on_change(), ex.ended_at.on_change())
        waited = nu.WaitUntil(
            atomic(moved), atomic(up), after=nu.RECHECK_AFTER, every=nu.RECHECK_EVERY
        )
        return waited >> node.set_run(run)

    def watch(at: nu.Nu) -> nu.Nu:
        run = nu.Str(at)

        def keep(last: nu.ObjectRef) -> nu.Nu:
            def read(now: nu.ObjectRef) -> nu.Nu:
                got = atomic(now.set(fallback_of(sid, slot, plane)))
                said = nu.Dict(now)
                reason = nu.Str(said["reason"])
                shown = nu.IfDo(
                    reason == "",
                    node.clear_fallback(),
                    node.set_fallback(reason, nu.Str(said["error"])),
                )
                moved = nu.Object(now) != nu.Object(last)
                return got >> nu.IfDo(moved, shown >> last.set(nu.Object(now)))

            body = arms.guard(nu.let(read, now=None), "fallback")
            also = nu.OnAny(
                row.kind.on_change(),
                row.classes.on_change(),
                Space.runs[run].ended_at.on_change(),
            )
            return follow_chain(chain_or_none(plane), body, also=also)

        return named(run) >> nu.let(keep, last=None)

    run_of = held.run
    followed = nu.ReconcileLatest(atomic(run_of.fallback("")), atomic(run_of.on_change()), watch)
    return arms.kept(followed, "fallback")


def slot_arm(
    arms: Arms, shell: Ref, space: SpaceRef, sid: nu.StrArg, slot: nu.Str, plane: nu.Str
) -> nu.Nu:
    """One open slot, live: its head, fallback, explorer and frames. Never ends.

    Cancelled when the slot closes, and on its way out it erases its node.
    An erase that cannot reach the tab (it closed, which is what cancelled
    the arm) has nothing left to clean.
    """
    node = slot_ref(shell, slot)
    live = nu.ParallelAsync(
        _head(arms, node, space, plane),
        _fallback(arms, node, sid, slot, plane),
        explorer_feed(arms, node, sid, slot, plane),
        cellframes(arms, space, sid, slot, plane),
    )
    erased = nu.TryCatch(node.erase(), catch=lambda _: nu.Noop())
    return nu.TryCatch(live, finally_=erased)
