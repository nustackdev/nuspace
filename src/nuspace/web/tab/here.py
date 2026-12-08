"""What a cell on a web pane reaches of its own pane: :func:`pane`.

A cell's run is its pane's own (nav adds one run per web-viewer pane, its
``env["web"]`` naming the tab and the pane), so the pane is read off the
run's env, with no lookup::

    import nuspace.web as web

    web.pane().follow("bottom")     # stay at the end as the cell appends
    web.pane().scroll("top")        # once
    web.pane().scroll_to(Here.cell)

The ref is rooted on the viewer, a nuspace region, so the ``.web`` selector's
transform leaves it where it is instead of landing it under the cell.

Kept out of :mod:`.ops`: those are store ops, this builds a browser ref.
Safe for a worker to import: it pulls in no server.
"""

from __future__ import annotations

from ..ops import pane_id
from ..ui.shell import Shell
from ..ui.viewer.ref import PaneRef, pane_ref


__all__ = ["pane"]


def pane() -> PaneRef:
    """The running cell's pane: the one its run draws in, ``env["web"]["pane"]``.

    Its writes reach only that pane on that tab: another pane on the same
    plane is another run. A run on no tab has no session and raises when
    one runs. Cost: O(1) to build, nothing read.

    Raises:
        LookupError: Run outside a cell run, where no Here is bound.
    """
    return pane_ref(Shell.viewer, pane_id())
