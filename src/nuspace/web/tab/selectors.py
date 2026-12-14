"""The web device's own selectors: ``.web``, a node drawing on the tab its run was asked from, and ``*``, every other node kept off it.

Declared as data, importable without starting the device: the kernel and
every carrier import this module, never the web server. An assembly hands
:func:`selectors` the two things only it knows, where web's tab sessions
answer and where uploads land, and puts the result first in the kernel's
selector map (``nuspace.selector.ordered``), so a web started later needs no
kernel restart.

A run on a tab has ``env["web"] = {"sid": ..., "slot": ..., "plane": ...}``
(nav asks for it on every plane viewer slot's run, and a plane hands its
env to its children). Three kinds of node load in one:

**The slot's plane** (the node running is ``env["web"]["plane"]``):
:class:`OnTab` gives it the tab's session and nothing more::

    piped_session(address, sid, uploads)    the socket proxy to the tab
      the plane's prog, as it is            its PlaneRef rooted on the shell

A plane draws itself through its PlaneRef (``nuspace.web.refs.plane.here``),
at ``shell/ui/<slot>/<run>/<plane>``: a mounted ref, so nothing reroots it,
and nothing is erased, since only the device erases a slot's drawing. A web
that does not answer fails the plane's run, which the slot's fallback shows
in place: runs are tab bound (nav stops them with their slot), and a prog
keeps a ui failure off its cells by running its ui apart from its
``supervise``.

**A cell of class web** in the run: its own session, what it drew last
erased, its bare ui chains landed under its own node in the slot's run::

    piped_session(address, sid, uploads)
      the cell's ui node erased              what its last start drew goes
      the program, its bare ui refs landed   CellRoot, at ``shell/ui/<slot>/<run>/<cell>``
      cancelled: the cell's ui node erased   it left the run's set

Rooted under the slot's run, so one plane in two slots of a tab is two runs
drawing in two places, never over each other, and a restarted slot's new
run never draws into the old one's.

A cell's drawing lives while the cell is in its run's set. Its prog
finishing, normally or by raising, keeps it: a static cell keeps what it
drew. Cancelled, the cell left the set (removed, scrolled out of a window,
restarted) or the run is going, and its node is erased then, by the cell's
own session, after its last frame. An erase that cannot reach the tab (it
closed) has nothing left to clean.

**Any other node** in the run: :class:`OffTab`, the ``*`` entry, runs it
with the tab's session hidden (``nu.Unbind(Session)``). A child placed in
the plane's own process inherits the plane's context, session included, and
its bare ui chains, never rerooted, would land at the tab's root paths. It
also sits around the two above, so each draws only through the session its
own entry binds.

The env is read where the prog runs (``Here.env``), never baked into the
transform, so one built prog serves every tab and slot. No ``web``
namespace in the env (a run from ``/.init``, an agent, a test): no
transform, the node runs headless. The slot's plane asks the address at
every load, so a web restarted on another port is found by its next run,
and holds the answer for the cells in its process; asking it raises when no
web says where it is, and that fails the node loading.

Safe for a worker to import.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from typing import TYPE_CHECKING

import nu
from nu.lang import UNSET, Unset
from nuspace.selector import EVERY
from nustd.ui.core.session import Session

from ..refs.shell import Shell
from ..shapes import CLASS
from .rooting import CellRoot, cell_ui
from .session import piped_session


if TYPE_CHECKING:
    from nuspace.cell import Cell
    from nuspace.selector import Entry


__all__ = ["CLASS", "NAMESPACE", "SELECTOR", "OffTab", "OnTab", "selectors"]


#: The selector the web device's entry is declared under: cells of class ``web``.
SELECTOR = f".{CLASS}"

#: The env namespace it reads: ``env["web"] = {"sid": ..., "slot": ..., "plane": ...}``.
NAMESPACE = "web"


def _on_tab(env: Mapping[str, object]) -> bool:
    """Whether a run's env names a tab: a ``web`` namespace with a sid."""
    web = env.get(NAMESPACE)
    return isinstance(web, Mapping) and bool(web.get("sid"))


def _env(field: str) -> nu.Str:
    """One field of the running node's ``env["web"]``, ``""`` when missing. Read where it runs."""
    from nuspace.kernel.here import Here

    return nu.Str(nu.Dict(nu.Dict(Here.env).get_item(NAMESPACE, {})).get_item(field, ""))


class OnTab:
    """``(cell, env) -> transforms``: the node on tab ``env["web"]["sid"]``, the plane as it is, a cell rooted in its slot.

    Args:
        address: Where web serves its tab sessions, ``host:port``: a term,
            read when the node's piped session opens. The assembly says how
            (local keeps it with its infra).
        uploads: The upload area's root, where the tab's posted files land.
            Not given, no upload view is bound.
        around: A bracket reading ``address`` opens inside, for what it
            needs (a client to where it is kept), shut once read. Not given,
            none. The slot's plane reads it and holds it for the cells it
            runs in its process, so only a node with no plane above it in
            its process reads it again.
    """

    __slots__ = ("address", "around", "key", "uploads")

    def __init__(
        self, address: nu.StrArg, uploads: str | Unset = UNSET, around: nu.Nu | Unset = UNSET
    ) -> None:
        self.address = address
        self.uploads = uploads
        self.around = around
        # Which entry asked: a cell reuses a plane's answer only from its own entry.
        self.key = uuid.uuid4().hex

    def __call__(self, cell: Cell, env: Mapping[str, object]) -> tuple[nu.Transform, ...]:
        """The one transform drawing the running node on the tab, or none when the run has no tab.

        The node is :func:`~nuspace.kernel.here.here_id`, read where the
        program runs, never ``cell``: that resolves only against Space.
        """
        if not _on_tab(env):
            return ()
        address, uploads, around, key = self.address, self.uploads, self.around, self.key

        # Asked with its client open for the read only, never for the node's life.
        looked = address if around is UNSET else nu.With(around, body=address)

        def on_tab(term: nu.Nu) -> nu.Nu:
            from nuspace.kernel.here import Here, here_id

            node, slot, run = here_id(), _env("slot"), nu.Str(Here.run)
            ui = cell_ui(Shell.shell, slot, run, node)
            rooted = CellRoot(Shell.shell, slot, run, node)(term)

            def piped(at: nu.StrArg, body: nu.Nu) -> nu.Nu:
                return piped_session(at, _env("sid"), body, uploads=uploads)

            # The plane asks once and holds the answer for the cells it runs
            # in its process; a cell with no plane frame in scope asks itself.
            plane = nu.let(_Asked, piped(nu.Str(_Asked.address), term), entry=key, address=looked)
            held = nu.If(nu.Str(_Asked.entry) == key, _Asked.address, looked)
            known = nu.TryCatch(held, errors=LookupError, catch=looked)
            cell = nu.let(lambda at: piped(nu.Str(at), ui.erase() >> _held(rooted, ui)), at=known)
            return nu.IfDo(node == _env("plane"), plane, cell)

        return (on_tab,)


class _Asked(nu.Shape):
    """Web's session address as the slot's plane asked it: bound with ``let`` around its run.

    The cells it runs in its own process read it here rather than ask
    again, those of the same entry (``entry``, its key) only. Its run is
    tab bound, so the answer outlives no web it names.
    """

    entry = nu.StrRef.slot()
    address = nu.StrRef.slot()


def _held(term: nu.Nu, ui: nu.Nu) -> nu.Nu:
    """``term``, its drawing ``ui`` erased if it is cancelled: kept when it returns or raises."""

    def ran(over: nu.ObjectRef) -> nu.Nu:
        body = nu.TryCatch(term, catch=lambda err: over.set(True) >> nu.Raise(err))
        erased = nu.TryCatch(ui.erase(), catch=lambda _: nu.Noop())
        return nu.TryCatch(body >> over.set(True), finally_=nu.IfDo(nu.Bool(over).not_(), erased))

    return nu.let(ran, over=False)


class OffTab:
    """``(cell, env) -> transforms``: the node with the tab's session hidden, for any node in a run on a tab.

    The ``*`` entry: a node of class web gets its own session from
    :class:`OnTab` inside it, any other runs headless even where its
    parent's run draws.
    """

    __slots__ = ()

    def __call__(self, cell: Cell, env: Mapping[str, object]) -> tuple[nu.Transform, ...]:
        """The one transform hiding the session, or none when the run has no tab."""
        if not _on_tab(env):
            return ()
        return (_off_tab,)


def _off_tab(term: nu.Nu) -> nu.Nu:
    """``term`` with no ui Session bound: its ui writes raise rather than reach a tab."""
    return nu.Unbind(Session, term)


def selectors(
    address: nu.StrArg, uploads: str | Unset = UNSET, around: nu.Nu | Unset = UNSET
) -> dict[str, Entry]:
    """The web device's selector map, for the kernel's: ``{".web": OnTab(...), "*": OffTab()}``.

    In that order, so for a node of class web the session :class:`OnTab`
    binds sits inside the one :class:`OffTab` hides.

    Args:
        address: Where web serves its tab sessions, a term read when a cell's session opens.
        uploads: The upload area's root. Not given, no upload view is bound.
        around: The bracket reading ``address`` needs. Not given, none.
    """
    return {SELECTOR: OnTab(address, uploads, around), EVERY: OffTab()}
