"""The space's text search: one index every run binds, and the ref that marks a string for it.

A spec marks a string searchable by declaring its slot an
:class:`IndexedStrRef` instead of a plain ``StrRef``. Nothing else changes
for the cell: it sets and erases the slot as any str leaf. Where a cell's
prog loads, each ``set`` on a marked leaf is kept in :data:`Search` and
each ``erase`` dropped from it (:mod:`nuspace.search`)::

    class Note(nuspace.Entity, name="notes.Note"):
        title = nuspace.IndexedStrRef.slot()   # searchable
        color = nustd.kv.StrRef.slot()         # not

Only State is indexed, and only a leaf written through its own ref: a
whole item set through its parent (``items[key].set(fields)``) puts
nothing. A doc in the index is the leaf's path below ``State``, nothing
else; a hit is read back from the store before it is shown.

:data:`Search` is a plain nustd value (``nustd.search.IndexRef``), bound
once per process, host and every worker, like the kv stores and
:data:`~nuspace.shapes.blob.Blobs`. Which backend it gets is the host's
(:mod:`nuspace.space.local.binding`).

Workers import this module: nothing here may pull in a server.
"""

from __future__ import annotations

import nustd.kv
import nustd.search


__all__ = ["IndexedStrRef", "Search"]


#: The space's text index over State. Bound in every process of an open.
Search = nustd.search.IndexRef("search")


class IndexedStrRef(nustd.kv.StrRef):
    """A str leaf kept in the space's text index: a marker, a ``StrRef`` in every other way.

    Declare a slot with it where a string should be found by what it says,
    eg a note's title or a file's name. A plain ``StrRef`` is never indexed.

    Notes:
        - Indexed when a cell's prog sets it through its own ref: the
          rewrite runs on every prog ``nuspace.load`` loads. A term built
          at run time, an op or the kernel writing it is not indexed.
        - Only under State: the index names State's leaves. Under any
          other store it is written as a plain ``StrRef``, never indexed.

    Example:
        class Note(nu.Shape):
            title = nuspace.IndexedStrRef.slot()
        nuspace.atomic(cell.state(Note).title.set("Groceries"))
    """
