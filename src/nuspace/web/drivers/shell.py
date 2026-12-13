"""The shell's menus, from the listing the store holds: the viewer's ``/`` menu, the sidebar's ``+`` popup."""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
from nuspace.ops.brackets import atomic

from ..ops.specs import entries, held
from ..refs.sidebar import set_registered
from ..refs.viewer import set_cell_specs
from ..shapes import Conn
from ._arms import Arms


if TYPE_CHECKING:
    from collections.abc import Iterable

    from nuspace.specs import CellSpec
    from nustd.ui.core import Ref


__all__ = ["listing_feed", "slash_entries"]


def slash_entries(cells: Iterable[CellSpec]) -> list[dict]:
    """The ``/`` menu's entries, ``{name, label, group, icon, description, tags}`` in registry order.

    Plain data, as the listing holds them (:func:`nuspace.web.ops.specs.entries`).
    """
    return entries(cells)


def listing_feed(viewer: Ref, sidebar: Ref) -> nu.Nu:
    """The menus of one tab, from the listing held: shipped at once and again on every scan. Never ends.

    The viewer gets the ``/`` menu's entries, the sidebar the ``+`` popup's
    (:mod:`.specs`). A reload chip pressed in any tab rescans, and every
    tab ships its menus again.
    """

    def ship(got: nu.ObjectRef) -> nu.Nu:
        listed = nu.Dict(got)
        return set_cell_specs(viewer, nu.List(listed["cells"])) >> set_registered(
            sidebar, nu.List(listed["planes"])
        )

    shipped = nu.let(ship, got=atomic(held()))
    return Arms("listing").state("listing", atomic(Conn.listing.on_change()), shipped)
