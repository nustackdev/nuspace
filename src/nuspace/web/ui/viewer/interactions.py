"""Everything the viewer and its panes say and hear, in the browser's own words.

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
- **Layout**, the pane's plane's arrangement of its cells in five areas
  (:mod:`nuspace.web.ops.layout`): shipped reconciled with the order, every
  area there, written whole as ``layout`` by ``layout.set``,
  ``layout.transfer`` (the target's layout) and ``cell.create`` (the layout
  with the new cell in place).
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
:mod:`.feed`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nuspace.web.ui.utils import event, write


if TYPE_CHECKING:
    from nu.lang import BoolArg, DictArg, ListArg, Nu, StrArg
    from nustd.ui.core import Changed, Ref


__all__ = [
    "ABSENT_MISSING",
    "FOLLOWS",
    "FOLLOW_BOTTOM",
    "FOLLOW_NONE",
    "SCROLL_BOTTOM",
    "SCROLL_CELL",
    "SCROLL_TOP",
    "STATES",
    "STATE_FAILED",
    "STATE_IDLE",
    "STATE_RUNNING",
    "STATE_STARTING",
    "STATE_STOPPED",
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


def set_order(pane: Ref, cells: ListArg[dict], layout: DictArg) -> Nu:
    """Replace which cells the pane shows, in order, each ``{id, name}``, and the layout drawing them.

    The one authority on membership: a cell not listed is not drawn, and
    what the browser keeps of it (contents, status, editor state) is
    dropped. ``layout`` is every area, all five keys (``top``, ``left``,
    ``body``, ``right``, ``bottom``), each rows top to bottom, reconciled
    with the cells (:func:`nuspace.web.ops.layout.get`): each ``{kind:
    "cell", cell}`` or ``{kind: "strip", columns: [{cells, share}]}``, read
    in the same commit as the cells, so the two always agree.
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

    See :func:`nuspace.web.ui.viewer.feed.cell_info` for its fields. Sent once per ask.
    """
    return write(pane, "set_cell_info", info=info)


def set_plane_info(pane: Ref, info: DictArg) -> Nu:
    """Answer a ``plane.info``: the pane's plane's info. Also the inspector's feed.

    See :func:`nuspace.web.ui.viewer.feed.plane_info` for its fields. Sent once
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
    """``{token, name, layout}``. ``token`` is the browser's, never an id.

    ``name`` names a CellSpec, whose install makes the cell (``""`` or
    unknown: the starter program). ``layout`` is the plane's layout with the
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
    """``{layout}``. The plane's layout written whole, every area: every reorder, strip, resize, move between areas."""
    return event(pane, "layout.set")


def on_transfer_layout(pane: Ref) -> Changed:
    """``{cell_id, plane_id, layout}``. A cell to another plane, then that plane's ``layout``.

    ``layout`` is the target's, the cell already in place. Two commits,
    ``cell.transfer`` then the target's view (``web.set_view(layout=)``): a
    set that fails leaves the cell transferred, drawn last in body.
    """
    return event(pane, "layout.transfer")


def on_restart_cell(pane: Ref) -> Changed:
    """``{cell_id}``. Runs the cell again in this pane: its exec restarted, or the pane's run when over."""
    return event(pane, "cell.restart")
