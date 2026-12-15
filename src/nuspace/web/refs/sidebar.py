"""The sidebar as one node on the browser's tree: the planes tree's folds and the add plane popup.

What the tree shows is the space store's (:mod:`.space`): the sidebar
driver feeds it each open branch as ``tree.*`` changes of plane ids, and
the browser watches each row it shows. Every write to a plane (create, rename, icon, delete, move)
is a core op and goes through SpaceRef, the same event a slot or the phone
sends. What stays the sidebar's own is which branches the tab has open, and
the specs rescan.

It holds one prop off the registry: ``registered``, what the add plane
popup offers, in order. Written after the shell boots and after every
rescan (``set_registered``), like the shell's ``/`` menu.

- **Events**, browser to host. One path per op under ``<sidebar>.ops.``.
- **Writes**, host to browser, on the sidebar's own path, tagged with an
  ``op`` key.

Nothing here reads or writes a store. Which op an event runs is
:mod:`nuspace.web.drivers.sidebar`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

from typing_extensions import Self

from nuspace.web.refs._base import MountedRef, event, write
from nuspace.web.refs.space import ROOT_ID as SPACE_ROOT_ID


if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from nu.lang import ListArg, Nu
    from nustd.ui.core import Changed, Ref


__all__ = [
    "KINDS",
    "KIND_PLANE",
    "KIND_SPACE",
    "ROOT_ID",
    "SidebarRef",
    "on_collapse",
    "on_expand",
    "on_page",
    "on_reload_specs",
    "set_registered",
]


#: The one row that stands for the space. Nobody stored it, nothing opens it.
KIND_SPACE = "space"

#: A plane. The only row that is in the store and the only one that opens.
KIND_PLANE = "plane"

#: Every kind a row can be, said on every row rather than guessed from an id.
KINDS = (KIND_SPACE, KIND_PLANE)

#: The space row's id, and its own parent: the browser takes the first self
#: parenting row as the root. Top level planes hang under it. SpaceRef's word
#: for the store's top level.
ROOT_ID = SPACE_ROOT_ID


# --- Writes: host -> browser --------------------------------------------------


def set_registered(sidebar: Ref, entries: ListArg[dict]) -> Nu:
    """Replace what the add plane popup offers: ``{name, label, group, icon, description}`` in order.

    Shipped as the tab opens and again after every rescan (the reload chip).
    """
    return write(sidebar, "set_registered", registered=entries)


# --- Events: browser -> host --------------------------------------------------


def on_expand(sidebar: Ref) -> Changed:
    """``{plane_id}``. The tab opened the branch: its children load."""
    return event(sidebar, "plane.expand")


def on_page(sidebar: Ref) -> Changed:
    """``{plane_id}``. The tab asked for a page more of the branch's child planes."""
    return event(sidebar, "plane.page")


def on_reload_specs(sidebar: Ref) -> Changed:
    """``{}``. The Specs section's reload chip: scan the installed packages again."""
    return event(sidebar, "specs.reload")


def on_collapse(sidebar: Ref) -> Changed:
    """``{plane_id}``. The tab closed the branch."""
    return event(sidebar, "plane.collapse")


class SidebarRef(MountedRef):
    """The planes tree's folds and the add plane popup, as one browser node."""

    _wire_type: ClassVar[str] = "SidebarRef"

    @classmethod
    def slot(cls, *, registered: Sequence[Mapping[str, object]] = ()) -> Self:
        """Mount the sidebar, seeded with registered Planes (the device writes the listing's after boot)."""
        return super().slot(registered=[dict(r) for r in registered])

    def on_expand(self) -> Changed:
        """``{plane_id}``."""
        return on_expand(self)

    def on_collapse(self) -> Changed:
        """``{plane_id}``."""
        return on_collapse(self)

    def on_page(self) -> Changed:
        """``{plane_id}``."""
        return on_page(self)

    def on_reload_specs(self) -> Changed:
        """``{}``."""
        return on_reload_specs(self)
