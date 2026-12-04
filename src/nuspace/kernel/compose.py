"""The composition blocks a plane's prog is written with: ``supervise`` and ``until_no_live_runs``.

A plane's prog is a real nu prog over its children. nuspace gives it the
pieces that know the store; ``nustd.pool`` gives it placement. The usual
shape, every child supervised, the prog over once none is live::

    def out():
        return nu.Race(nuspace.supervise(), nuspace.until_no_live_runs())

``supervise(place)`` keeps one arm per live child of the running plane,
keyed by ``(id, prog_version, restart token)``: a new child starts, an
edited prog restarts just that child, a restart request (``execs.restart``)
restarts one child, a removed or moved child is cancelled, a stopped one
ends and stays down. Each arm runs the child's ``cell_body`` where
``place`` puts it, isolated: a raise, or a process lost under it, ends that
exec ``failed`` and nothing else. ``place`` has a pool teleport's shape,
``place(body, **args)``, so a pool facade fits as it is::

    nuspace.supervise()                                         # in this process
    nuspace.supervise(lambda body, **a: tasks.Pool(TAG).teleport(body, **a))
    nuspace.supervise(own_process)                              # see below

``until_no_live_runs()`` returns once every live child has run to its end
for its current key (or is stopped): the plane's run is over.

Both read :class:`~nuspace.places.Here`: they run inside a plane's
``cell_body``, under its run, in whatever process its prog runs.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
from nuspace import ops
from nuspace.ops.brackets import atomic
from nuspace.places import Here, here_id
from nuspace.shapes import EXIT_FAILED, Space
from nuspace.utils.policies import report
from nustd.functools import reduce
from nustd.pool.pools import mp

from .body import cell_body
from .interactions import Item, ItemPart, KeyBelow, LostText, Merged


if TYPE_CHECKING:
    from collections.abc import Callable, Mapping


__all__ = ["in_process", "own_process", "supervise", "until_no_live_runs"]


_RECHECK = {"after": nu.RECHECK_AFTER, "every": nu.RECHECK_EVERY}


def in_process(body: Callable[..., nu.Nu], **args: nu.Nu) -> nu.Nu:
    """Run ``body`` here, as a task of the prog: the default placement."""
    return nu.let(body, **args)


def own_process(body: Callable[..., nu.Nu], **args: nu.Nu) -> nu.Nu:
    """Run ``body`` on a carrier of its own from the process's mp pool, let go once it ends.

    The pool a carrier opens holds the stores and a nested mp pool, so a
    plane run there can place its own children the same way.
    """
    pool = mp.Pool()

    def held(carrier: nu.ObjectRef) -> nu.Nu:
        return nu.TryCatch(pool.teleport(body, carrier, **args), finally_=pool.stop(carrier))

    return nu.let(held, carrier=pool.launch())


def _sheet() -> nu.Nu:
    """The running run's exec sheet."""
    return Space.execs[Here.run]


def _depth() -> nu.Int:
    """The length of the running run's own chain: where exec keys start in ``Here.cell``."""
    return nu.Int(nu.Len(nu.List(Space.runs[Here.run].cell)))


def _key(child: nu.StrArg, depth: nu.Nu) -> nu.Str:
    """A child's exec key in the running run."""
    return nu.Str(KeyBelow(Here.cell, depth, child))


def _stopped_out(child: nu.StrArg, depth: nu.Nu) -> nu.Bool:
    """Whether a child is stopped and its attempt is over: out of the live set."""
    key = _key(child, depth)
    row = Space.execs[Here.run].cells[key]
    return row.stopped_at.exists().and_(ops.execs.live(Here.run, key).not_())


def _items(depth: nu.Nu) -> nu.List:
    """The live set's reconcile keys: every live child but the stopped, ``id|version|token``."""
    node = here_id()

    def item(c: nu.Nu) -> nu.Str:
        child = nu.Str(c)
        token = Space.execs[Here.run].cells[_key(child, depth)].token.fallback("")
        return nu.Str(Item(child, Space.nodes[child].prog_version.fallback(0), token))

    kept = reduce(
        lambda acc, c: nu.If(
            _stopped_out(nu.Str(c), depth), acc, nu.List(acc) + nu.List.of(item(c))
        ),
        ops.node.children(node),
        nu.Literal([]),
    )
    return nu.List(kept)


def _changes() -> nu.Nu:
    """What moves the live set: the plane's version (children, their progs), the execs' lives and asks."""
    sheet = _sheet()
    return nu.OnAny(
        atomic(Space.nodes[here_id()].version.on_change()),
        atomic(sheet.live.on_change()),
        atomic(sheet.asked_at.on_change()),
    )


def _child_body(
    cell: nu.ObjectRef,
    run: nu.ObjectRef,
    env: nu.ObjectRef,
    key: nu.ObjectRef,
    version: nu.ObjectRef,
    ran: nu.ObjectRef,
) -> nu.Nu:
    """A child's ``cell_body``, over the values its placement ships."""
    return cell_body(cell, run=nu.Str(run), env=env, key=nu.Str(key), version=version, ran=ran)


def supervise(
    place: Callable[..., nu.Nu] | None = None,
    *,
    env: Mapping[str, object] | nu.Nu | None = None,
) -> nu.Nu:
    """Keep one isolated arm per live child of the running plane, keyed by ``(id, prog_version, token)``.

    Never returns: race it with :func:`until_no_live_runs`. Level, with the
    standard re-checks: a missed notification is a late start, never a
    lost one. Cost per pass: O(children), a few point reads each.

    Args:
        place: Where a child runs: ``place(body, **args)`` runs the lambda
            ``body`` over ``args`` to its end (a pool facade's ``teleport``
            fits). None runs each child here, as a task.
        env: Namespaces to override for the children, on top of the
            plane's own env (``Here.env``), which they inherit. None: the
            plane's own, as it is.
    """
    placing = place or in_process
    if env is None:
        handed: nu.Nu = Here.env
    else:
        handed = Merged(Here.env, env if isinstance(env, nu.Nu) else nu.Literal(dict(env)))

    def held(depth: nu.ObjectRef) -> nu.Nu:
        def arm(item: nu.Nu) -> nu.Nu:
            child = nu.Str(ItemPart(item, 0))
            version = ItemPart(item, 1)
            ran = ItemPart(item, 2)
            key = _key(child, depth)
            chain = nu.List(Here.cell) + nu.List.of(child)

            def lost(err: nu.Nu) -> nu.Nu:
                settled = ops.execs.settle(
                    Here.run,
                    key,
                    chain,
                    version=version,
                    ran=ran,
                    exit=EXIT_FAILED,
                    error=LostText(err),
                )
                return report("supervise", child, LostText(err)) >> atomic(settled)

            placed = placing(
                _child_body, cell=chain, run=Here.run, env=handed, key=key, version=version, ran=ran
            )
            return nu.TryCatch(placed, catch=lost)

        return nu.ReconcileLatestEach(
            atomic(_items(depth)), _changes(), lambda i: arm(i), **_RECHECK
        )

    return nu.let(held, depth=atomic(_depth()))


def _done(child: nu.Str, depth: nu.Nu) -> nu.Bool:
    """Whether a child is over for the live set: stopped and over, or ended at its current key."""
    key = _key(child, depth)
    row = Space.execs[Here.run].cells[key]
    live = ops.execs.live(Here.run, key)
    current = (row.version.fallback(-1) == Space.nodes[child].prog_version.fallback(0)).and_(
        row.ran.fallback("") == row.token.fallback("")
    )
    ended = row.ended_at.exists().and_(current).and_(live.not_())
    return nu.Bool(ended).or_(_stopped_out(child, depth))


def until_no_live_runs() -> nu.Nu:
    """Return once every live child of the running plane has run to its end, or is stopped.

    The end of a plane's prog: a child with no attempt yet for its current
    key (just added, just edited, just restarted) keeps it going. A plane
    with no children is over at once. Level, with the standard re-checks.
    Cost per wake: O(children), a few point reads each.
    """

    def held(depth: nu.ObjectRef) -> nu.Nu:
        children = ops.node.children(here_id())
        over = reduce(lambda ok, c: nu.Bool(ok).and_(_done(nu.Str(c), depth)), children, True)
        return nu.WaitUntil(_changes(), atomic(nu.Bool(over)), **_RECHECK)

    return nu.let(held, depth=atomic(_depth()))
