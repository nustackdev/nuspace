"""What is kept of Pages, in ``State``."""

from __future__ import annotations

import nu
import nustd.kv as kv
from nucell.run import Here, Run
from nucell_std.state import state


__all__ = ["Opened", "PageState", "on_params", "params"]


class PageState(nu.Shape):
    """What a Page keeps."""

    #: The ids of its Blocks as they are shown. It may name some that are gone,
    #: and miss some that somebody else added.
    order = kv.PrimitiveListRef.slot()


class Opened(nu.Shape):
    """What a tab keeps of the Pages in it."""

    #: The open Pages by id, each with the params it was opened with.
    pages = kv.DictRef.slot(kv.PrimitiveDictRef)


def _kept() -> kv.PrimitiveDictRef:
    page = Run.from_id(Here.run).parent()
    return state(Opened, page.parent().cell).pages[page.cell]


def params() -> nu.Dict[str, str]:
    """The params of the Page this Block is on, as in ``/c/growth?team=a``, in this window. ``{}`` for none.

    ::

        nu.Reconcile(on_params(), shown.set(params().get_item("team", "all")))

    Of a name that is given twice, the last one counts.
    """
    return nu.Dict(kv.atomic(_kept().fallback({})))


def on_params() -> nu.Nu:
    """Told when :func:`params` change. The Block goes on, nothing runs again by itself."""
    return kv.atomic(_kept().on_change())
