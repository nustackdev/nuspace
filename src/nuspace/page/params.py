"""The params a Page was opened with, for its Blocks to read."""

from __future__ import annotations

import nu
import nustd.kv as kv
from nucell.run import Here, Run
from nucell_std.state import state


__all__ = ["Opened", "on_params", "params"]


class Opened(nu.Shape):
    """What a tab keeps of what is open in it, in ``State``."""

    #: The open Pages by id, each with the params it was opened with.
    pages = kv.DictRef.slot(kv.PrimitiveDictRef)
    #: The other Cells that are open, by id.
    cells = kv.PrimitiveListRef.slot()


def _kept() -> kv.PrimitiveDictRef:
    page = Run.from_id(Here.run).parent()
    return state(Opened, page.parent().cell).pages[page.cell]


def params() -> nu.Dict[str, str]:
    """The params of the Page this Block is on, as in ``/c/growth?team=a``, in this window. ``{}`` for none.

    ::

        import nu
        import nustd.ui as ui
        from nuspace.page import on_params, params

        def team():
            shown = ui.TextRef("team").set(params().get_item("team", "all"))
            return nu.Reconcile(on_params(), shown)

    Of a name that is given twice, the last one counts.
    """
    return nu.Dict(kv.atomic(_kept().fallback({})))


def on_params() -> nu.Nu:
    """Told when :func:`params` change. The Block goes on, nothing runs again by itself."""
    return kv.atomic(_kept().on_change())
