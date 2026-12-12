"""The plane layout: how a web plane arranges its cells, in five pane areas of rows.

A plane's live cells (Space, its entries of kind cell) are membership: the
cell belongs to the plane, its order means nothing here. ``View.layout``
(Web) is the arrangement, one plain value read and written whole (so a move
between areas is one write), a dict of areas, each a list of rows:

- ``top`` and ``bottom``: stuck to the pane's edges while body scrolls;
- ``body``: the scrolling middle;
- ``left`` and ``right``: rails beside body, cell rows only.

``AREAS`` (``top, left, body, right, bottom``) is also the reading order. A
row is:

- ``{kind: "cell", cell}``: a cell alone on its row;
- ``{kind: "strip", columns: [{cells, share}]}``: columns side by side at
  their shares (summing to 1), the cells of a column stacked.

No item ids: a row or a column is addressed by the cells in it. An older
value, a plain list of rows, reads as body, and :func:`set` takes one as
body too.

**Eventually consistent with ``cells``, through two ops only.** The raw slot
is internal; :func:`get` and :func:`set` are the only readers and writers,
both plain kv terms around one pure host, :data:`~.model.LayoutReconcile`: one
pass over the areas in reading order, cells no longer on the plane dropped
by the strip rules, a cell in two places kept by the first in reading order,
a cell in no area appended to body as its own row. Every area is there in
what it gives. No pruner, no reaction.

- :func:`get`: the main read, heals the slot (0 or 1 write). Only the pane
  calls it, on open and on every reship, so one change is reconciled once
  per open plane. Code reading a layout calls it too; no op does.
- :func:`set`: every edit. The browser sends the whole new layout; it is
  checked on the shape and reconciled on the way in, so a stale view never
  writes a broken layout.

A cell made or removed with the core ops alone lands in the layout on the
next :func:`get` (last in body): an open pane on its reship, a closed plane when opened. A
cell that leaves is dropped for good: no old spot is kept. The browser
never uses ``cell.move``; it stays for headless use. A cell dropped on
another plane is ``cell.transfer`` then ``web.set_view(layout=)`` on the
target, two commits (Space, then Web), transfer first.

``model``
    The areas' shape check and the reconcile, plain python and their hosts.
``ops``
    :func:`get`, :func:`set`.
"""

from nuspace.web.ops.layout.ops import get, set


__all__ = ["get", "set"]
