"""One open slot, live: its node, its plane and trail, its run, its fallback. Host only.

A slot is a record (``Conn.connections[sid].slots[slot]``), and this arm
is everything the device says about it, on its node at ``shell/slots/<slot>``
(:mod:`nuspace.web.refs.slot`). It never draws the plane: the plane's prog
does, through its PlaneRef. It holds no plane logic, and writes no row of
the tab's store: the header watches the entries and nodes it names
(:mod:`.rows`).

- **head**: ``set_slot {plane, trail}``, the ids of the planes above it,
  shipped again when the chain to root moves (a removal, a move above) or
  the plane lands after its slot opened. Ships only when it differs from
  the last.
- **run**: ``set_run``, the run whose drawing the slot shows (``Slot.run``),
  once its attempt began, and again for each new attempt (a restart is a
  new attempt on the same Run): the browser shows that run's subtree of
  ``shell/ui/<slot>``.
- **fallback**: why the slot shows no plane body (``set_fallback``), or
  none: ``absent`` for no plane or a removed one; for a slot the plane draws,
  ``failed`` when its run ended failed, or ended with a child whose latest
  attempt failed, with the error. Followed per attempt of the slot's run. ``silent`` (the run is live and no PlaneRef came) and
  ``protocol`` are the browser's to say: whether a PlaneRef landed, and
  what it speaks, is its tree's, and worker frames pass the device untouched.
- **explorer**: :mod:`.explorer`, while the explorer draws the slot.

Its first write mounts the node, and the arm erases it on its way out,
however it goes, so a closed slot leaves nothing behind.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nuspace
from nuspace.cell import Cell
from nuspace.ops.brackets import atomic
from nuspace.shapes import EXIT_FAILED, EXIT_LOST, STATE_ENDED, Space
from nuspace.utils.watch import follow_chain

from ..ops import viewer_of
from ..ops.info import chain_or_none, trail
from ..refs.slot import FALLBACK_ABSENT, FALLBACK_FAILED, slot_ref
from ..shapes import VIEWER_PLANE, Conn
from .explorer import explorer_feed


if TYPE_CHECKING:
    from nustd.ui.core import Ref

    from ..refs.slot import SlotRef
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
    it), or ended with a child in its failed set, with the run's own
    error. An explorer slot runs nothing and draws whatever the plane
    holds. Never ``silent``: the browser says it, from its own tree. Cost:
    O(depth).
    """
    held = Conn.connections[sid].slots[slot]
    run = nu.Str(held.run.fallback(""))
    pr = Space.runs[run]
    known = nu.Bool(nu.If(run == "", False, Space.runs.contains(run)))
    exit_ = nu.Str(pr.exit.fallback(""))
    ended = nu.Bool(nu.If(known, pr.state.fallback("") == STATE_ENDED, False))
    kids = pr.failed_children
    failing = nu.Bool(nu.If(kids.exists(), nu.Bool(nu.Not(kids)).not_(), False))
    failed = ended.and_((exit_ == EXIT_FAILED).or_(exit_ == EXIT_LOST).or_(failing))
    drawn = viewer_of(plane, held.viewer.fallback("")) == VIEWER_PLANE
    reason = nu.If(
        _there(plane).not_(),
        FALLBACK_ABSENT,
        nu.If(drawn.and_(failed), FALLBACK_FAILED, ""),
    )
    error = nu.If(nu.Str(reason) == FALLBACK_FAILED, pr.error.fallback(""), "")
    return nu.Dict.of(reason=reason, error=error)


def _head(arms: Arms, node: SlotRef, plane: nu.Str) -> nu.Nu:
    """The slot's plane and trail, ``set_slot`` when the trail's ids differ from the last shipped.

    Woken along the chain to root, and by the plane's kind (a plane landing
    after its slot opened). A rename moves no id: the names are the
    entries' rows.
    """

    def keep(last: nu.ObjectRef) -> nu.Nu:
        def ship(held: nu.ObjectRef) -> nu.Nu:
            now = nu.List(held)
            moved = nu.Object(now) != nu.Object(last)
            return nu.IfDo(moved, node.set_slot(plane, now) >> last.set(nu.Object(now)))

        body = arms.guard(nu.let(ship, held=atomic(trail(plane))), "head")
        also = Space.nodes[plane].kind.on_change()
        return follow_chain(chain_or_none(plane), body, also=also)

    return arms.kept(nu.let(keep, last=None), "head")


def _fallback(arms: Arms, node: SlotRef, sid: nu.StrArg, slot: nu.Str, plane: nu.Str) -> nu.Nu:
    """The slot's run and fallback, shipped as they move: followed per attempt of the slot's run, and through the plane's chain.

    Each attempt the slot's run makes names the run first (``set_run``),
    then its fallback follows, shipped again from scratch. A run is named
    once an attempt began, or it ended: a run still waiting for its first
    attempt draws nothing yet, and the browser times a named run's first
    paint (``silent``). ``""`` and a run with no row are named at once.
    """
    held = Conn.connections[sid].slots[slot]
    row = Space.nodes[plane]

    def named(run: nu.Str, attempt: nu.Str) -> nu.Nu:
        ex = Space.runs[run]
        known = nu.Bool(nu.If(run == "", False, Space.runs.contains(run)))
        began = (attempt != "").or_(ex.state.fallback("") == STATE_ENDED)
        up = nu.Bool(nu.If(known, began, True))
        waited = nu.WaitUntil(
            atomic(ex.state.on_change()), atomic(up), after=nu.RECHECK_AFTER, every=nu.RECHECK_EVERY
        )
        return waited >> node.set_run(run)

    def attempt(run: nu.Str, at: nu.Nu) -> nu.Nu:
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
                Space.runs[run].state.on_change(),
            )
            return follow_chain(chain_or_none(plane), body, also=also)

        return named(run, nu.Str(at)) >> nu.let(keep, last=None)

    def watch(at: nu.Nu) -> nu.Nu:
        run = nu.Str(at)
        current = Space.runs[run].attempt
        return nu.ReconcileLatest(
            atomic(current.fallback("")),
            atomic(current.on_change()),
            lambda a: attempt(run, a),
            after=nu.RECHECK_AFTER,
        )

    run_of = held.run
    followed = nu.ReconcileLatest(atomic(run_of.fallback("")), atomic(run_of.on_change()), watch)
    return arms.kept(followed, "fallback")


def slot_arm(arms: Arms, shell: Ref, sid: nu.StrArg, slot: nu.Str, plane: nu.Str) -> nu.Nu:
    """One open slot, live: its head, fallback and explorer. Never ends.

    Cancelled when the slot closes, and on its way out it erases its node.
    An erase that cannot reach the tab (it closed, which is what cancelled
    the arm) has nothing left to clean.
    """
    node = slot_ref(shell, slot)
    live = nu.ParallelAsync(
        _head(arms, node, plane),
        _fallback(arms, node, sid, slot, plane),
        explorer_feed(arms, node, sid, slot, plane),
    )
    erased = nu.TryCatch(node.erase(), catch=lambda _: nu.Noop())
    return nu.TryCatch(live, finally_=erased)
