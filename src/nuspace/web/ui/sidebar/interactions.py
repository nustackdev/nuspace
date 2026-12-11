"""Everything the sidebar says and hears, in the browser's own words.

- **Events**, browser to host. One path per op under ``<sidebar>.ops.``.
- **Writes**, host to browser, on the sidebar's own path, tagged with an
  ``op`` key: a branch of the tree, the add plane popup, a row's facts.

Nothing here reads or writes a store. Which op an event runs is
:mod:`.feed`. The browser never mints ids: ``plane.create`` carries a
throwaway token, and what it made comes back on the tab's toast ref as
``created`` under that token.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nuspace.web.ui.utils import event, write


if TYPE_CHECKING:
    from nu.lang import ListArg, Nu, StrArg
    from nustd.ui.core import Changed, Ref


__all__ = [
    "KINDS",
    "KIND_PLANE",
    "KIND_SPACE",
    "ROOT_ID",
    "on_collapse",
    "on_create_plane",
    "on_delete_plane",
    "on_expand",
    "on_move_plane",
    "on_plane_info",
    "on_reload_specs",
    "on_rename_plane",
    "on_set_icon",
    "set_branch",
    "set_plane_info",
    "set_registered",
]


#: The one row that stands for the space. Nobody stored it, nothing opens it.
KIND_SPACE = "space"

#: A plane. The only row that is in the store and the only one that opens.
KIND_PLANE = "plane"

#: Every kind a row can be, said on every row rather than guessed from an id.
KINDS = (KIND_SPACE, KIND_PLANE)

#: The space row's id, and its own parent: the browser takes the first self
#: parenting row as the root. Top level planes hang under it. A word, never a
#: minted id, and the browser's name for the store's top level.
ROOT_ID = "space"


# --- Writes: host -> browser --------------------------------------------------


def set_branch(sidebar: Ref, parent: StrArg, ids: ListArg[str], rows: ListArg[dict]) -> Nu:
    """Replace one branch of the tree: the planes under ``parent``, in order, and the rows that changed.

    ``parent`` is a plane id, or :data:`ROOT_ID` for the top level. ``ids``
    is the whole branch in order; ``rows`` only the rows new or changed
    since the branch last shipped, each ``{id, kind, title, parent, spec,
    icon, system, hidden}``. A row has no children of its own here: its
    branch ships them while it is open. An id that left the branch drops
    its row, unless the row was shipped since under another parent (a
    transfer). ``ids`` empty is the branch closed.

    ``hidden`` is whether the plane's name starts with ``.``: the feed sends
    every plane, the browser hides those behind its switch.
    """
    return write(sidebar, "set_branch", parent=parent, ids=ids, rows=rows)


def set_registered(sidebar: Ref, entries: ListArg[dict]) -> Nu:
    """Replace what the add plane popup offers: ``{name, label, group, icon, description}`` in order.

    Shipped as the tab opens and again after every rescan (the reload chip).
    """
    return write(sidebar, "set_registered", registered=entries)


def set_plane_info(sidebar: Ref, info: Nu) -> Nu:
    """The answer to a ``plane.info``: what the plane is, with no pane and no run.

    ``{plane_id, spec, label, cells, children, created_at, modified_at}``
    (:func:`nuspace.web.ui.viewer.feed.plane_facts`).
    """
    return write(sidebar, "set_plane_info", info=info)


# --- Events: browser -> host --------------------------------------------------


def on_create_plane(sidebar: Ref) -> Changed:
    """``{token, parent_id, spec, title}``. ``token`` is the browser's, what the made plane comes back under.

    ``spec`` names the registered PlaneSpec to create, ``""`` for the empty
    plane; ``parent_id`` is a plane id or :data:`ROOT_ID`.
    """
    return event(sidebar, "plane.create")


def on_rename_plane(sidebar: Ref) -> Changed:
    """``{plane_id, title}``."""
    return event(sidebar, "plane.rename")


def on_delete_plane(sidebar: Ref) -> Changed:
    """``{plane_id}``."""
    return event(sidebar, "plane.delete")


def on_move_plane(sidebar: Ref) -> Changed:
    """``{plane_id, parent_id, before?, after?}``.

    ``before`` or ``after`` is a sibling under ``parent_id``, neither the end.
    """
    return event(sidebar, "plane.move")


def on_set_icon(sidebar: Ref) -> Changed:
    """``{plane_id, icon}``. ``icon`` is ``lucide:<name>``, ``emoji:<char>``, ``gricon:<seed>`` or ``""``."""
    return event(sidebar, "plane.icon")


def on_expand(sidebar: Ref) -> Changed:
    """``{plane_id}``. The tab opened the branch: its children load."""
    return event(sidebar, "plane.expand")


def on_plane_info(sidebar: Ref) -> Changed:
    """``{plane_id}``. A tree row's menu opened: answered once with :func:`set_plane_info`."""
    return event(sidebar, "plane.info")


def on_reload_specs(sidebar: Ref) -> Changed:
    """``{}``. The Specs section's reload chip: scan the installed packages again."""
    return event(sidebar, "specs.reload")


def on_collapse(sidebar: Ref) -> Changed:
    """``{plane_id}``. The tab closed the branch."""
    return event(sidebar, "plane.collapse")
