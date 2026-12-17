"""The space's core stores: the roots, their fixed containers, and how each is told apart.

A space keeps its data split by what the data is, one root shape per
store. The root class is the store's tag: kv refs find their navigator by
it. Each is declared as a :class:`~nuspace.shapes.store.Store` record::

    Space   what the space is
    State   what programs keep

That is the logical split. Where each lives is an assembly's call: local
keeps one SQLite file per store.

A device keeps its own stores beside these (the web device:
:mod:`nuspace.web.stores`).

A container never written is absent, and reading one (its length, its keys,
whether it holds an id) raises. So each store's fixed containers are made
when the space is initialized, by its ``init`` term: only where missing,
so it is safe to run again on an existing space. The live indexes the kernel follows are
the kernel's own, made by ``nuspace.kernel.seed`` after these. A row's own
containers are made by the op that adds the row. Each store's init term is
bare, as ops are; :func:`init` is core's whole init, the Space format
checked first, one commit per store.
"""

from __future__ import annotations

import nu
import nustd.kv
import nustd.time
from nuspace.errors import Refused

from .node import NOOP, PLANE, ROOT
from .space import FORMAT, Space
from .state import State
from .store import Store


__all__ = [
    "CORE",
    "SPACE_STORE",
    "STATE_STORE",
    "backfill",
    "init",
    "init_space",
    "init_state",
]


def _format(throwaway: nu.BoolArg) -> nu.Nu:
    """Refuse a store of another layout; stamp :data:`FORMAT`, ``created_at`` and ``throwaway`` on a fresh one.

    A store with no format is fresh: all three are written, once.

    Raises:
        Refused: The store holds another format. No converter.
    """
    info = Space.info
    other = info.format.exists().and_(info.format != FORMAT)
    why = "the Space store holds another store format; this nuspace reads format "
    return (
        nu.Reject(other, why, FORMAT, " only", exc_cls=Refused)
        >> info.format.init(FORMAT)
        >> info.created_at.init(nustd.time.time())
        >> info.throwaway.init(throwaway)
    )


def _root() -> nu.Nu:
    """The root plane ``/``, made once: system, a noop prog, its entry list and name index empty.

    It has no entry of its own: nothing contains it.
    """
    root = Space.nodes[ROOT]

    def made(now: nu.ObjectRef) -> nu.Nu:
        return (
            root.kind.set(PLANE)
            >> root.prog.set(NOOP)
            >> root.fabrics.set([])
            >> root.classes.set([])
            >> root.system.set(True)
            >> root.icon.set("")
            >> root.meta.set(nu.Dict.create())
            >> root.prog_version.set(1)
            >> root.spec.set("")
            >> root.created_at.set(now)
            >> root.modified_at.set(now)
            >> Space.entries[ROOT].children.set(nu.Dict.create())
            >> Space.indexes.by_name[ROOT].ids.set(nu.Dict.create())
            >> Space.indexes.child_planes.set(nu.Dict.create())
            >> Space.indexes.child_planes[ROOT].ids.set(nu.Dict.create())
            >> Space.entries[ROOT].plane_count.set(0)
            >> Space.entries[ROOT].cell_count.set(0)
        )

    return nu.IfDo(Space.nodes.contains(ROOT).not_(), nu.let(made, now=nustd.time.time()))


def init_space(throwaway: nu.BoolArg = False) -> nu.Nu:
    """The Space store ready: format checked, every fixed container and the root plane made where missing.

    One term, one commit: the format, ``created_at``, ``throwaway`` (whether
    the space is made to be removed at close), the containers and the
    root plane ``/`` land together. ``info.path`` is the assembly's, ``info.opened_at``
    the kernel's, written at every kernel start. ``run_indexes.live`` is the
    kernel's too: ``nuspace.kernel.seed``, run after this.

    Raises:
        Refused: The store holds another format.
    """
    indexes = Space.indexes
    return (
        _format(throwaway)
        >> Space.nodes.init(nu.Dict.create())
        >> Space.entries.init(nu.Dict.create())
        >> indexes.by_node.init(nu.Dict.create())
        >> indexes.by_name.init(nu.Dict.create())
        >> indexes.by_spec.init(nu.Dict.create())
        >> indexes.planes.init(nu.Dict.create())
        >> indexes.cells.init(nu.Dict.create())
        >> Space.removed.init(nu.Dict.create())
        >> Space.tickets.init(nu.Dict.create())
        >> Space.runs.init(nu.Dict.create())
        >> Space.run_indexes.history.init(nu.Dict.create())
        >> _root()
    )


def _keys(ref: nu.Nu) -> nu.List:
    """A mapping's keys, ``[]`` when it was never written."""
    return nu.List(nu.If(ref.exists(), nu.list(ref.keys()), nu.Literal([])))


#: The class a plane that draws itself on the web carries (``nuspace.web.shapes.CLASS``).
#: Core never reads it; only :func:`backfill` writes it, for planes made before the class picked it.
_WEB = "web"


def _draws(node: nu.StrArg) -> nu.Bool:
    """Whether a node's prog draws: ``"ui"`` among its ``fabrics``. One read."""
    return nu.Bool(nu.List(Space.nodes[node].fabrics.fallback([])).contains("ui"))


def _tagged(plane: nu.StrArg) -> nu.Nu:
    """``web`` added to a plane's classes when it lacks it and its prog or one of its live cells draws.

    What picked a plane's drawing before its own class did, so a plane
    that drew keeps drawing. O(its entries).
    """
    entries = Space.entries[plane].children
    classes = nu.List(Space.nodes[plane].classes.fallback([]))

    def drawn(n: nu.ObjectRef) -> nu.Bool:
        kid = nu.Str(n)
        live = entries[kid].removed_at.exists().not_()
        return live.and_(Space.nodes[kid].kind != PLANE).and_(_draws(kid))

    draws = _draws(plane).or_(nu.Int(nu.Count(_keys(entries).iter().filter(drawn))) > 0)
    return nu.IfDo(
        classes.contains(_WEB).not_().and_(draws),
        Space.nodes[plane].classes.set(classes + nu.List.of(_WEB)),
    )


def backfill() -> nu.Nu:
    """What a Space made before the kept child planes index and live counts lacks, written. Once.

    Gated on root's ``Children.cell_count``: a space made since has it from
    its init, and the backfill writes it last, in the same term, so one
    filled is never filled again. For root and every plane: its child
    planes index rebuilt from its live entries, in their order, and its
    ``cell_count`` and ``plane_count``. A space older than the index as
    well: every plane but root whose prog or a live cell draws gets the
    ``web`` class when it lacks it, since that class picks whether a plane
    draws itself, not its cells. A bare term, one commit under ``atomic``.
    Cost: O(planes + their entries), the first time; one read after.
    """
    index = Space.indexes.child_planes
    tagging = index.exists().not_()

    def plane(p: nu.ObjectRef, tag: nu.ObjectRef) -> nu.Nu:
        pid = nu.Str(p)
        entries = Space.entries[pid]
        ids = index[pid].ids

        def live(n: nu.ObjectRef) -> nu.Bool:
            return entries.children[nu.Str(n)].removed_at.exists().not_()

        def kind(n: nu.ObjectRef) -> nu.Bool:
            return Space.nodes[nu.Str(n)].kind == PLANE

        def counted(kids: nu.ObjectRef) -> nu.Nu:
            held = nu.List(kids)
            planes = held.iter().filter(kind).to_list()
            listed = ids.set(nu.Dict.create()) >> nu.ForEachDo(
                planes, lambda n: ids.set_item(n, True)
            )
            return (
                listed
                >> entries.plane_count.set(nu.List(planes).len())
                >> entries.cell_count.set(held.len() - nu.List(planes).len())
            )

        kept = nu.let(counted, kids=_keys(entries.children).iter().filter(live).to_list())
        return kept >> nu.IfDo(nu.Bool(tag).and_(pid != ROOT), _tagged(pid))

    def fill(tag: nu.ObjectRef) -> nu.Nu:
        others = nu.ForEachDo(_keys(Space.indexes.planes), lambda p: plane(p, tag))
        return index.init(nu.Dict.create()) >> others >> plane(ROOT, tag)

    filled = Space.entries[ROOT].cell_count.exists()
    return nu.IfDo(filled.not_(), nu.let(fill, tag=tagging))


def init_state() -> nu.Nu:
    """The State store ready: node State and the Entities root made where missing. Root's is the space's."""
    return State.nodes.init(nu.Dict.create()) >> State.entities.init(nu.Dict.create())


#: What the space is: info, nodes, entries, indexes, removals, tickets and runs.
SPACE_STORE = Store(Space, init_space)

#: What programs keep: State per node, and Entities.
STATE_STORE = Store(State, init_state)

#: The stores every open of a space has, whatever its devices.
CORE = (SPACE_STORE, STATE_STORE)


def init(throwaway: nu.BoolArg = False) -> nu.Nu:
    """Core's init: the Space format checked, then Space's and State's containers. A commit per store.

    Idempotent: what is there is left as it is. An assembly runs it once,
    when it inits a space, before the kernel's seed and every device's init.
    ``throwaway`` is recorded in ``Space.info`` when the space is made.

    Raises:
        Refused: The Space store holds another format. Nothing is written.
    """
    return nustd.kv.atomic(init_space(throwaway)) >> nustd.kv.atomic(init_state())
