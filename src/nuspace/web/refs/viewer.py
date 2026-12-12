"""The viewer and its panes as nodes on the browser's tree.

:class:`ViewerRef` is the desk area. It keeps only what every pane shares:
``cell_specs``, the ``/`` menu's entries in order, each with its tags, which
is how the input line finds what typing creates. They are written after the
shell boots and after every rescan (``set_cell_specs``), since the Cells are
the host's registry and the shell is a static class. It hears
``planes.open``, the tab's layout, and every cell's own ui hangs under it at
``viewer/cells/<pane>/<cell>``.

:class:`PaneRef` is one open pane, at ``viewer/panes/<pane>``: everything
that pane shows, and everything it says. Its first write mounts it, the
feed erases it when the pane closes. It never asks what kind of plane it
draws; what it reads off the plane is its head (name, icon, ``system``),
its web flags (``editable``, ``width``) and which viewer draws it, and those
go back through the pane's own ops.

A pane's body scroll is driven here too, by the server or by a cell on the
pane (``nuspace.web.pane()``): :meth:`PaneRef.follow` keeps it at its end as
it grows, :meth:`PaneRef.scroll` and :meth:`PaneRef.scroll_to` move it once.
Scrollers are a pane's only, so there is no ref of their own.

Everything the viewer and its panes say and hear, in the browser's own words.

- **Events**, browser to host. One path per op under ``<ref>.ops.``. The
  viewer hears one, ``planes.open``: which panes are open is a fact about
  the viewer. Everything a pane does rides its own path, so no event names
  its plane: the path says it.
- **Writes**, host to browser, on a pane's own path, tagged with an ``op``
  key, each with what one watch changes: ``set_head`` (how the pane heads
  its plane), ``set_order`` (which cells show, in order, their names and
  the layout drawing them), ``set_cell`` (one cell's contents),
  ``set_cell_status`` (one cell's state), ``set_trail`` and
  ``set_absent``. ``set_absent`` stands in for the head when the pane has
  no plane to draw, and a later ``set_head`` clears it. Any order is fine:
  the browser keeps each beside the others.
- **Layout**, the pane's plane's arrangement of its cells
  (:mod:`nuspace.web.ops.layout`): shipped reconciled with the order, written
  whole as ``rows`` by ``layout.set``, ``layout.transfer`` (the target's
  rows) and ``cell.create`` (the rows with the new cell in place).
- **Targets**, one ask and one answer on a pane's path: ``cell.targets``
  asks for the planes a cell can be transferred to, ``set_targets``
  answers once. Nothing watches them after.
- **Cell info**, the same: ``cell.info`` asks for what one cell is and how
  it last ran in the pane's run, ``set_cell_info`` answers once with it.
  ``plane.info`` and ``set_plane_info`` do it for the pane's own plane.
- **The ``/`` menu**, on the viewer's path: ``set_cell_specs`` replaces
  its entries, as the tab opens and after every rescan. The browser takes
  any write to the viewer but ``set_resolved`` as props.
- **URLs**, one ask and one answer on the viewer's path: ``url.resolve``
  asks which cell a ``/c/<path>`` URL names, ``set_resolved`` answers.
- **Scroll**, host or cell to browser, on the same path: ``set_follow`` is
  state the node keeps (pin the body to its end as it grows), ``scroll`` a
  one shot command, applied once per new ``seq``. Whether the user is at
  the end stays in the browser: nothing comes back.

Nothing here reads or writes a store. Which op an event runs is
:mod:`nuspace.web.drivers.viewer`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

from typing_extensions import Self

import nu
from nuspace.utils import MintId
from nuspace.web.refs._base import MountedRef, event, write


if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from nu.lang import BoolArg, DictArg, ListArg, Nu, StrArg
    from nustd.ui.core import Changed, Ref


__all__ = [
    "ABSENT_MISSING",
    "FOLLOWS",
    "FOLLOW_BOTTOM",
    "FOLLOW_NONE",
    "PANES",
    "SCROLL_BOTTOM",
    "SCROLL_CELL",
    "SCROLL_TOP",
    "STATES",
    "STATE_FAILED",
    "STATE_IDLE",
    "STATE_RUNNING",
    "STATE_STARTING",
    "STATE_STOPPED",
    "PaneRef",
    "PanesRef",
    "ViewerRef",
    "on_cell_info",
    "on_create_cell",
    "on_delete_cell",
    "on_delete_plane",
    "on_move_cell",
    "on_open",
    "on_plane_info",
    "on_rename_plane",
    "on_resolve",
    "on_restart_cell",
    "on_restart_plane",
    "on_set_icon",
    "on_set_layout",
    "on_set_web",
    "on_targets",
    "on_transfer_cell",
    "on_transfer_layout",
    "on_update_cell",
    "pane_ref",
    "scroll",
    "set_absent",
    "set_cell",
    "set_cell_info",
    "set_cell_specs",
    "set_cell_status",
    "set_follow",
    "set_head",
    "set_order",
    "set_plane_info",
    "set_resolved",
    "set_targets",
    "set_trail",
]


#: The segment every open pane's node sits under, one level below the viewer:
#: ``viewer/panes/<pane>``. The browser's spelling is
#: ``pkgs/ts/nuspace-ui/src/pane/state.ts``.
PANES = "panes"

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

#: What a cell's status can say. The browser's contract (``types.ts``).
STATES = (STATE_IDLE, STATE_STARTING, STATE_RUNNING, STATE_STOPPED, STATE_FAILED)

#: No plane by that id.
ABSENT_MISSING = "missing"


#: The body scrolls only when the user scrolls it.
FOLLOW_NONE = "none"

#: The body stays at its end as it grows, until the user scrolls up.
FOLLOW_BOTTOM = "bottom"

#: What ``set_follow`` takes. The browser's contract (``pane/scroll.ts``).
FOLLOWS = (FOLLOW_NONE, FOLLOW_BOTTOM)

#: Where a ``scroll`` goes: the body's start, its end, or one of its cells.
SCROLL_TOP = "top"
SCROLL_BOTTOM = "bottom"
SCROLL_CELL = "cell"


# --- Writes: host -> pane -------------------------------------------------------


def set_head(
    pane: Ref,
    *,
    title: StrArg,
    icon: StrArg,
    system: BoolArg,
    editable: BoolArg,
    width: StrArg,
    viewer: StrArg,
) -> Nu:
    """Replace how the pane heads its plane: its name and icon, and how it shows.

    ``system`` is whether remove refuses the plane, so the pane offers no
    delete. ``editable`` and ``width`` are its web flags. ``viewer`` is
    which viewer draws it, ``web`` or ``inspector``
    (:data:`~nuspace.web.shapes.VIEWERS`). Clears a :func:`set_absent`.
    Every open pane is answered with one or with a :func:`set_absent`, or
    it loads forever.
    """
    return write(
        pane,
        "set_head",
        title=title,
        icon=icon,
        system=system,
        editable=editable,
        width=width,
        viewer=viewer,
    )


def set_order(pane: Ref, cells: ListArg[dict], layout: ListArg[dict]) -> Nu:
    """Replace which cells the pane shows, in order, each ``{id, name}``, and the layout drawing them.

    The one authority on membership: a cell not listed is not drawn, and
    what the browser keeps of it (contents, status, editor state) is
    dropped. ``layout`` is the rows, top to bottom, reconciled with the
    cells (:func:`nuspace.web.ops.layout.get`): each ``{kind: "cell", cell}``
    or ``{kind: "strip", columns: [{cells, share}]}``, read in the same
    commit as the cells, so the two always agree.
    """
    return write(pane, "set_order", cells=cells, layout=layout)


def set_cell(pane: Ref, cell: DictArg) -> Nu:
    """Replace one cell's contents: ``{id, source, draws, classes}``.

    Its name rides :func:`set_order`. One for a cell the order does not
    list (yet, or any more) is kept by the browser and not drawn.
    """
    return write(pane, "set_cell", cell=cell)


def set_absent(pane: Ref, reason: StrArg) -> Nu:
    """Say the pane has nothing to draw, and why.

    ``reason`` is :data:`ABSENT_MISSING` (no plane by that id, or a
    removed one). It stands in for the head; a later :func:`set_head`
    clears it. A plane without ui is never absent: the inspector draws it.
    """
    return write(pane, "set_absent", reason=reason)


def set_cell_status(pane: Ref, status: DictArg) -> Nu:
    """Say what one of the pane's cells is doing: ``{cell_id, state, error}``."""
    return write(pane, "set_cell_status", status=status)


def set_trail(pane: Ref, trail: ListArg[dict]) -> Nu:
    """Say which planes sit above the pane's, top first, each ``{id, title}``."""
    return write(pane, "set_trail", trail=trail)


def set_targets(pane: Ref, planes: ListArg[dict]) -> Nu:
    """Answer a ``cell.targets``: the planes a cell can be transferred to, each ``{id, title, icon}``.

    Every web plane that is editable, not removed and not a system plane,
    the pane's own included: the browser leaves it out. Sent once per ask.
    """
    return write(pane, "set_targets", planes=planes)


def set_cell_info(pane: Ref, info: DictArg) -> Nu:
    """Answer a ``cell.info``: one cell's info, its ``cell_id`` among it, so a late answer is told apart.

    See :func:`nuspace.web.drivers.viewer.cell_info` for its fields. Sent once per ask.
    """
    return write(pane, "set_cell_info", info=info)


def set_plane_info(pane: Ref, info: DictArg) -> Nu:
    """Answer a ``plane.info``: the pane's plane's info. Also the inspector's feed.

    See :func:`nuspace.web.drivers.viewer.plane_info` for its fields. Sent once
    per ask, and pushed on every change to an inspector pane.
    """
    return write(pane, "set_plane_info", info=info)


def set_follow(pane: Ref, follow: StrArg) -> Nu:
    """Say whether the pane's body follows its end: :data:`FOLLOW_NONE` or :data:`FOLLOW_BOTTOM`.

    Kept on the node until the next one or the pane closes. While it is
    bottom, the user scrolling up pauses it and coming back to the end
    resumes it, in the browser alone.
    """
    return write(pane, "set_follow", follow=follow)


def scroll(pane: Ref, *, to: StrArg, cell_id: StrArg, smooth: BoolArg, seq: StrArg) -> Nu:
    """Scroll the pane's body once: to :data:`SCROLL_TOP`, :data:`SCROLL_BOTTOM` or :data:`SCROLL_CELL`.

    ``cell_id`` names the cell for ``cell`` and is ``""`` otherwise. The
    browser applies a command once per new ``seq``, so the same one landing
    again (a remount, a replay) moves nothing, while two scrolls to the same
    place, each with its own ``seq``, both move.
    """
    return write(pane, "scroll", to=to, cell_id=cell_id, smooth=smooth, seq=seq)


# --- Events: browser -> viewer ----------------------------------------------------


def on_open(viewer: Ref) -> Changed:
    """The panes the browser has open, their planes and params. ``{pane_ids, planes, params}``.

    The full ordered list of pane ids every time, left to right, not a
    delta. ``planes`` is pane id to the plane it shows (one plane may show
    in several panes), ``params`` pane id to ``{key: str}``, one entry per
    pane.
    """
    return event(viewer, "planes.open")


def on_resolve(viewer: Ref) -> Changed:
    """``{url}``: a ``/c/`` URL the browser landed on, to be told the cell it names.

    Answered once with :func:`set_resolved` on the viewer. A permalink
    (``/c/@<id>``) needs no ask: the browser opens it by id.
    """
    return event(viewer, "url.resolve")


def set_cell_specs(viewer: Ref, entries: ListArg[dict]) -> Nu:
    """Replace the ``/`` menu: ``{name, label, group, icon, description, tags}`` in registry order.

    Shipped as the tab opens and again after every rescan (the reload chip).
    """
    return write(viewer, "set_cell_specs", cell_specs=entries)


def set_resolved(viewer: Ref, url: StrArg, id: StrArg) -> Nu:
    """Answer a ``url.resolve``: the id ``url`` names, ``""`` for nothing (a name missing, a removed cell).

    On the viewer's own path, ``url`` echoed so the browser matches it to
    its ask. Sent once per ask; a rename later is the pane's to follow
    (its head and trail carry the names).
    """
    return write(viewer, "set_resolved", url=url, id=id)


# --- Events: browser -> pane --------------------------------------------------------
#
# The pane's plane is the path's, never a field.


def on_rename_plane(pane: Ref) -> Changed:
    """``{title}``. Renames the pane's plane."""
    return event(pane, "plane.rename")


def on_set_icon(pane: Ref) -> Changed:
    """``{icon}``: ``lucide:<name>``, ``emoji:<char>``, ``gricon:<seed>`` or ``""``."""
    return event(pane, "plane.icon")


def on_delete_plane(pane: Ref) -> Changed:
    """``{}``. Removes the pane's plane and everything under it."""
    return event(pane, "plane.delete")


def on_set_web(pane: Ref) -> Changed:
    """``{flags}``. Sets the plane's web flags given: ``editable``, ``width``."""
    return event(pane, "plane.web")


def on_restart_plane(pane: Ref) -> Changed:
    """``{}``. Runs the pane's plane again, a new run."""
    return event(pane, "plane.restart")


def on_create_cell(pane: Ref) -> Changed:
    """``{token, name, rows}``. ``token`` is the browser's, never an id.

    ``name`` names a CellSpec, whose install makes the cell (``""`` or
    unknown: the starter program). ``rows`` is the plane's layout with the
    token where the new cell sits: the cell is added first, then the layout
    set with the token read as its id. What was made comes back on the
    tab's toast ref as ``created`` under the token.
    """
    return event(pane, "cell.create")


def on_update_cell(pane: Ref) -> Changed:
    """``{cell_id, source}``. Replaces the prog, nothing else."""
    return event(pane, "cell.update")


def on_delete_cell(pane: Ref) -> Changed:
    """``{cell_id}``."""
    return event(pane, "cell.delete")


def on_move_cell(pane: Ref) -> Changed:
    """``{cell_id, before?, after?}``. Moves one cell among its plane's, neither anchor the end."""
    return event(pane, "cell.move")


def on_targets(pane: Ref) -> Changed:
    """``{}``. Asks for the planes a cell can be transferred to, answered with :func:`set_targets`."""
    return event(pane, "cell.targets")


def on_plane_info(pane: Ref) -> Changed:
    """``{}``. Asks for what the pane's plane is and how it runs here, answered with :func:`set_plane_info`."""
    return event(pane, "plane.info")


def on_cell_info(pane: Ref) -> Changed:
    """``{cell_id}``. Asks for what the cell is and how it last ran, answered with :func:`set_cell_info`."""
    return event(pane, "cell.info")


def on_transfer_cell(pane: Ref) -> Changed:
    """``{cell_id, plane_id, before?, after?}``. Transfers one cell to another plane, neither anchor its end."""
    return event(pane, "cell.transfer")


def on_set_layout(pane: Ref) -> Changed:
    """``{rows}``. The plane's layout written whole: every reorder, strip, column, resize on a web plane."""
    return event(pane, "layout.set")


def on_transfer_layout(pane: Ref) -> Changed:
    """``{cell_id, plane_id, rows}``. A cell to another plane, then that plane's layout as ``rows``.

    ``rows`` are the target's, the cell already in place. Two commits,
    ``cell.transfer`` then the target's view (``web.set_view(layout=)``): a
    set that fails leaves the cell transferred, drawn last.
    """
    return event(pane, "layout.transfer")


def on_restart_cell(pane: Ref) -> Changed:
    """``{cell_id}``. Runs the cell again in this pane: its exec restarted, or the pane's run when over."""
    return event(pane, "cell.restart")


class ViewerRef(MountedRef):
    """The desk area: what every pane shares, as one browser node."""

    _wire_type: ClassVar[str] = "ViewerRef"

    @classmethod
    def slot(cls, *, cell_specs: Sequence[Mapping[str, object]] = ()) -> Self:
        """Mount the viewer, seeded with a ``/`` menu (the device writes the listing's after boot)."""
        return super().slot(cell_specs=[dict(s) for s in cell_specs])

    def on_open(self) -> Changed:
        """``{pane_ids, planes, params}``, the full ordered list."""
        return on_open(self)

    def on_resolve(self) -> Changed:
        """``{url}``: a ``/c/`` URL to resolve."""
        return on_resolve(self)

    def set_resolved(self, url: StrArg, id: StrArg) -> Nu:
        """Answer a ``url.resolve``: the id the URL names, ``""`` for nothing."""
        return set_resolved(self, url, id)


class PanesRef(MountedRef):
    """The level every open pane hangs under. Holds nothing, draws nothing."""

    _wire_type: ClassVar[str] = "PanesRef"


class PaneRef(MountedRef):
    """One open plane, as one browser node: its head, cells and layout, statuses and trail."""

    _wire_type: ClassVar[str] = "PaneRef"

    def set_head(
        self,
        *,
        title: StrArg,
        icon: StrArg,
        system: BoolArg,
        editable: BoolArg,
        width: StrArg,
        viewer: StrArg,
    ) -> Nu:
        """Replace how the pane heads its plane, and which viewer draws it. Clears an absent."""
        return set_head(
            self,
            title=title,
            icon=icon,
            system=system,
            editable=editable,
            width=width,
            viewer=viewer,
        )

    def set_order(self, cells: ListArg[dict], layout: ListArg[dict]) -> Nu:
        """Replace which cells the pane shows, in order, with their names, and the layout drawing them."""
        return set_order(self, cells, layout)

    def set_cell(self, cell: DictArg) -> Nu:
        """Replace one cell's contents."""
        return set_cell(self, cell)

    def set_absent(self, reason: StrArg) -> Nu:
        """Say the pane has nothing to draw: its plane is missing."""
        return set_absent(self, reason)

    def set_cell_status(self, status: DictArg) -> Nu:
        """Say what one cell is doing."""
        return set_cell_status(self, status)

    def set_targets(self, planes: ListArg[dict]) -> Nu:
        """Answer a ``cell.targets`` ask with the planes a cell can be transferred to."""
        return set_targets(self, planes)

    def set_cell_info(self, info: DictArg) -> Nu:
        """Answer a ``cell.info`` ask with one cell's info."""
        return set_cell_info(self, info)

    def set_plane_info(self, info: DictArg) -> Nu:
        """Answer a ``plane.info`` ask with the pane's plane's info."""
        return set_plane_info(self, info)

    def set_trail(self, trail: ListArg[dict]) -> Nu:
        """Say which planes sit above the pane's, top first."""
        return set_trail(self, trail)

    def follow(self, mode: StrArg = FOLLOW_BOTTOM) -> Nu:
        """Keep the pane's body at its end as it grows (``"bottom"``), or stop (``"none"``).

        The node keeps it, so it holds across redraws until the next call or
        the pane closes. The user scrolling up pauses it, coming back to the
        end resumes it.

        Raises:
            ValueError: ``mode`` is not one of those two.
        """
        modes = FOLLOWS
        known = nu.List.of(*modes).contains(mode)
        why = f"follow takes one of {', '.join(modes)}, not "
        return nu.Ensure(known, why, mode, exc_cls=ValueError) >> set_follow(self, mode)

    def scroll(self, to: StrArg = SCROLL_BOTTOM, *, smooth: BoolArg = False) -> Nu:
        """Scroll the pane's body once, to ``"top"`` or ``"bottom"``.

        Each run mints its own ``seq``, so running it twice scrolls twice.

        Raises:
            ValueError: ``to`` is not one of those two.
        """
        ends = (SCROLL_TOP, SCROLL_BOTTOM)
        known = nu.List.of(*ends).contains(to)
        why = f"scroll goes to one of {', '.join(ends)}, not "
        scrolled = scroll(self, to=to, cell_id="", smooth=smooth, seq=MintId("sc"))
        return nu.Ensure(known, why, to, "; a cell is scroll_to", exc_cls=ValueError) >> scrolled

    def scroll_to(self, cell: StrArg, *, smooth: BoolArg = False) -> Nu:
        """Scroll the pane's body once, so the cell ``cell`` (an id, eg ``Here.cell``) starts at its top."""
        return scroll(self, to=SCROLL_CELL, cell_id=cell, smooth=smooth, seq=MintId("sc"))

    def on_rename_plane(self) -> Changed:
        """``{title}``."""
        return on_rename_plane(self)

    def on_set_icon(self) -> Changed:
        """``{icon}``."""
        return on_set_icon(self)

    def on_delete_plane(self) -> Changed:
        """``{}``."""
        return on_delete_plane(self)

    def on_set_web(self) -> Changed:
        """``{flags}``."""
        return on_set_web(self)

    def on_restart_plane(self) -> Changed:
        """``{}``."""
        return on_restart_plane(self)

    def on_create_cell(self) -> Changed:
        """``{cell_id, name, rows}``."""
        return on_create_cell(self)

    def on_update_cell(self) -> Changed:
        """``{cell_id, source}``."""
        return on_update_cell(self)

    def on_delete_cell(self) -> Changed:
        """``{cell_id}``."""
        return on_delete_cell(self)

    def on_move_cell(self) -> Changed:
        """``{cell_id, before?, after?}``."""
        return on_move_cell(self)

    def on_targets(self) -> Changed:
        """``{}``."""
        return on_targets(self)

    def on_transfer_cell(self) -> Changed:
        """``{cell_id, plane_id, before?, after?}``."""
        return on_transfer_cell(self)

    def on_set_layout(self) -> Changed:
        """``{rows}``."""
        return on_set_layout(self)

    def on_transfer_layout(self) -> Changed:
        """``{cell_id, plane_id, rows}``."""
        return on_transfer_layout(self)

    def on_restart_cell(self) -> Changed:
        """``{cell_id}``."""
        return on_restart_cell(self)


def pane_ref(viewer: Ref, pane: StrArg) -> PaneRef:
    """The pane ``pane`` under ``viewer``: ``viewer/panes/<pane>``.

    Args:
        viewer: The ref panes are drawn on, bound to its place on the shell.
        pane: The pane id, any ``StrArg`` (eg ``web.pane_id()``).
    """
    return PaneRef(pane, parent_ref=PanesRef(PANES, parent_ref=viewer))
