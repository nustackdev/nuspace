"""SpaceRef: the core ops as one browser node, and the browser's one picture of the space.

**Events**, browser to host, in nustd style: one ``Changed(space, <event>)``
each, the payload ``{event, ...fields}`` on the node's own path. One event
is one core op, whatever surface sent it: a rename from a sidebar row, a
slot's header or the phone is the same ``rename``. Entry ops address
``{id, parent}``, node ops ``{id}``. ``parent`` is a plane id or
:data:`ROOT_ID` for the top level.

    NodeActions   create, rename, set_icon, remove, restore, move, transfer
    ProgActions   set_prog, set_classes
    RunActions    restart
    InfoActions   info, targets

The groups are for reading only: every client gets every event.

**Writes**, host to browser, on the node's own path, tagged with an ``op``
key. Each is keyed so many writers (a slot's driver, a CellFrame's, the
sidebar's) never collide:

    set_nodes    upsert ``{nodes: [node]}``, each :data:`NODE_FIELDS`
    drop_nodes   ``{ids}``: removed, or gone from the space
    tree.insert  ``{parent, ids, after}``: child planes in, right after ``after``
    tree.remove  ``{parent, ids}``: child planes out
    tree.clear   ``{parent}``: every child plane of a branch out (it closed)
    tree.more    ``{parent, more}``: whether a branch holds child planes past its page
    set_status   ``{slot, id, state, error}``: a shown id's state in one slot's run

A sidebar branch is a window of a parent's child planes, kept by change in
the grammar of :mod:`.lists`; the browser asks a page more with
SidebarRef ``plane.page``.

**Answers**, one :class:`Answer` command per ``info`` or ``targets`` ask,
``{token, value}``, under the ask's throwaway token. ``targets {token,
before}`` answers a page, ``{items, cursor}``: ask again with ``before:
cursor`` for the next, until ``cursor`` is ``""``.

Nothing here reads or writes a store. Which op an event runs is
:mod:`nuspace.web.drivers.space`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

from nuspace.web.refs._base import MountedRef, write
from nustd.ui.core import Changed, Send


if TYPE_CHECKING:
    from nu.lang import BoolArg, ListArg, Nu, StrArg
    from nustd.ui.core import Ref


__all__ = [
    "EVENTS",
    "NODE_FIELDS",
    "ROOT_ID",
    "STATES",
    "STATE_FAILED",
    "STATE_IDLE",
    "STATE_INVALID",
    "STATE_RUNNING",
    "STATE_STARTING",
    "STATE_STOPPED",
    "Answer",
    "SpaceRef",
    "answer",
    "drop_nodes",
    "set_nodes",
    "set_status",
    "tree_clear",
    "tree_insert",
    "tree_more",
    "tree_remove",
]


#: The id the browser calls the space's top level by, and the top level
#: planes' ``parent``. A word, never a minted id.
ROOT_ID = "space"

#: Every event SpaceRef sends, in its groups' order.
EVENTS = (
    "create",
    "rename",
    "set_icon",
    "remove",
    "restore",
    "move",
    "transfer",
    "set_prog",
    "set_classes",
    "restart",
    "info",
    "targets",
)

#: What one node of ``set_nodes`` carries. ``source`` and ``draws`` only for
#: a shown cell (its CellFrame's); a node sent without them keeps the ones
#: the browser holds.
NODE_FIELDS = (
    "id",
    "kind",
    "name",
    "title",
    "icon",
    "classes",
    "system",
    "parent",
    "spec",
    "source",
    "draws",
)

#: Its source does not build: nothing runs.
STATE_INVALID = "invalid"

#: Nothing running, and nothing wrong the last time.
STATE_IDLE = "idle"

#: Asked for, not up yet.
STATE_STARTING = "starting"

#: Up, or on its way down.
STATE_RUNNING = "running"

#: Asked to stop, or killed.
STATE_STOPPED = "stopped"

#: Raised, or its worker died under it.
STATE_FAILED = "failed"

#: What a status can say. The browser's contract (``space/types.ts``).
STATES = (
    STATE_INVALID,
    STATE_IDLE,
    STATE_STARTING,
    STATE_RUNNING,
    STATE_STOPPED,
    STATE_FAILED,
)


# --- Writes: host -> browser --------------------------------------------------


def set_nodes(space: Ref, nodes: ListArg[dict]) -> Nu:
    """Upsert nodes by id, each :data:`NODE_FIELDS`. A field left out keeps what the browser holds."""
    return write(space, "set_nodes", nodes=nodes)


def drop_nodes(space: Ref, ids: ListArg[str]) -> Nu:
    """Drop nodes by id: removed, or gone from the space."""
    return write(space, "drop_nodes", ids=ids)


def tree_insert(space: Ref, parent: StrArg, ids: ListArg[str], after: StrArg) -> Nu:
    """Child planes ``ids`` of ``parent``, in order, right after ``after`` (``""``: first). One held moves."""
    return write(space, "tree.insert", parent=parent, ids=ids, after=after)


def tree_remove(space: Ref, parent: StrArg, ids: ListArg[str]) -> Nu:
    """Child planes ``ids`` of ``parent`` out of its branch."""
    return write(space, "tree.remove", parent=parent, ids=ids)


def tree_clear(space: Ref, parent: StrArg) -> Nu:
    """Every child plane of ``parent`` out of its branch: it closed."""
    return write(space, "tree.clear", parent=parent)


def tree_more(space: Ref, parent: StrArg, more: BoolArg) -> Nu:
    """Whether ``parent`` holds child planes past its branch's page."""
    return write(space, "tree.more", parent=parent, more=more)


def set_status(space: Ref, slot: StrArg, id: StrArg, state: StrArg, error: StrArg) -> Nu:
    """Say what ``id`` is doing in slot ``slot``'s run: one of :data:`STATES`, its error when failed."""
    return write(space, "set_status", slot=slot, id=id, state=state, error=error)


class Answer(Send):
    """The answer to an ask, ``{token, value}``: shipped as ``answer``, once per ask."""

    _payload_fields = ("token", "value")


def answer(space: Ref, token: StrArg, value: object) -> Nu:
    """Answer the ask sent with ``token``."""
    return Answer(space, token, value)


# --- The node -----------------------------------------------------------------


class SpaceRef(MountedRef):
    """The core ops, heard, and the space as the browser holds it, written. One per tab."""

    _wire_type: ClassVar[str] = "SpaceRef"

    def on(self, event: str) -> Changed:
        """Every ``event`` the browser sends: one of :data:`EVENTS`.

        Raises:
            ValueError: ``event`` is none of them.
        """
        if event not in EVENTS:
            msg = f"SpaceRef sends no {event!r}; its events are {', '.join(EVENTS)}"
            raise ValueError(msg)
        return Changed(self, event)

    def set_nodes(self, nodes: ListArg[dict]) -> Nu:
        """Upsert nodes by id."""
        return set_nodes(self, nodes)

    def drop_nodes(self, ids: ListArg[str]) -> Nu:
        """Drop nodes by id."""
        return drop_nodes(self, ids)

    def tree_insert(self, parent: StrArg, ids: ListArg[str], after: StrArg) -> Nu:
        """Child planes in, right after ``after``."""
        return tree_insert(self, parent, ids, after)

    def tree_remove(self, parent: StrArg, ids: ListArg[str]) -> Nu:
        """Child planes out."""
        return tree_remove(self, parent, ids)

    def tree_clear(self, parent: StrArg) -> Nu:
        """A branch emptied."""
        return tree_clear(self, parent)

    def tree_more(self, parent: StrArg, more: BoolArg) -> Nu:
        """Whether a branch holds child planes past its page."""
        return tree_more(self, parent, more)

    def set_status(self, slot: StrArg, id: StrArg, state: StrArg, error: StrArg) -> Nu:
        """Say what ``id`` is doing in slot ``slot``'s run."""
        return set_status(self, slot, id, state, error)

    def answer(self, token: StrArg, value: object) -> Nu:
        """Answer the ask sent with ``token``."""
        return answer(self, token, value)
