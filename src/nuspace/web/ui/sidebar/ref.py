"""The sidebar as one node on the browser's tree.

A component ref like ``ButtonRef``, only wider: it renders the tree of web
planes. It holds no state and knows no store; everything it ships is
handed to it.

It holds one prop off the registry: ``registered``, what the add plane
popup offers, in order. Written after the shell boots and after every
rescan (``set_registered``), like the viewer's ``/`` menu.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

from typing_extensions import Self

from nuspace.web.ui.sidebar import interactions
from nuspace.web.ui.utils import MountedRef


if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence

    from nu.lang import ListArg, Nu, StrArg
    from nuspace.specs import PlaneSpec
    from nustd.ui.core import Changed


__all__ = ["SidebarRef", "registered_entries"]


def registered_entries(planes: Iterable[PlaneSpec]) -> list[dict]:
    """The popup's entries, ``{name, label, group, icon, description, tags}`` in registry order.

    Plain data, as the listing holds them (:func:`nuspace.web.ops.specs.entries`).
    """
    from nuspace.web.ops.specs import entries  # specs reads the web's shapes

    return entries(planes)


class SidebarRef(MountedRef):
    """The web planes, as one browser node."""

    _wire_type: ClassVar[str] = "SidebarRef"

    @classmethod
    def slot(cls, *, registered: Sequence[Mapping[str, object]] = ()) -> Self:
        """Mount the sidebar, seeded with registered Planes (the device writes the listing's after boot)."""
        return super().slot(registered=[dict(r) for r in registered])

    def set_branch(self, parent: StrArg, ids: ListArg[str], rows: ListArg[dict]) -> Nu:
        """Replace one branch of the tree."""
        return interactions.set_branch(self, parent, ids, rows)

    def on_create_plane(self) -> Changed:
        """``{plane_id, parent_id, spec, title}``."""
        return interactions.on_create_plane(self)

    def on_rename_plane(self) -> Changed:
        """``{plane_id, title}``."""
        return interactions.on_rename_plane(self)

    def on_delete_plane(self) -> Changed:
        """``{plane_id}``."""
        return interactions.on_delete_plane(self)

    def on_move_plane(self) -> Changed:
        """``{plane_id, parent_id, before?, after?}``."""
        return interactions.on_move_plane(self)

    def on_set_icon(self) -> Changed:
        """``{plane_id, icon}``."""
        return interactions.on_set_icon(self)

    def on_plane_info(self) -> Changed:
        """``{plane_id}``."""
        return interactions.on_plane_info(self)

    def on_expand(self) -> Changed:
        """``{plane_id}``."""
        return interactions.on_expand(self)

    def on_collapse(self) -> Changed:
        """``{plane_id}``."""
        return interactions.on_collapse(self)
