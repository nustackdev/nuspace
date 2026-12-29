"""What the Blocks over one file share: the item that each keeps, and an editor over it.

A file is an item of one kind, so such a Block can only be pointed at one that
keeps the same kind.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nustd.kv as kv
from nucell.cell import Cell
from nucell_std.entity import item
from nuspace.std.blocks.editor import Keeper, Setting, editor
from nuspace.std.entities import Audio, File, Image, Video


if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    import nustd.ui as ui
    from nuspace.std.entities import Seen


__all__ = ["KEPT", "file_editor", "keeper"]


#: The key of the one item that a Block keeps.
KEPT = "value"

#: The Blocks that keep one item of a kind, by their Specs.
_KEEPERS = {
    Image: ["nuspace.image", "nuspace.camera"],
    Video: ["nuspace.video", "nuspace.camera"],
    Audio: ["nuspace.audio", "nuspace.mic"],
    File: ["nuspace.file"],
}


def keeper(kind: type[Seen]) -> Keeper:
    """The Blocks that keep an item of ``kind``: ours, and any other that has one."""

    def is_one(cell: nu.StrArg) -> nu.Nu:
        ours = nu.List(_KEEPERS[kind]).contains(Cell.from_id(cell).spec.fallback(""))
        return nu.Or(ours, kv.atomic(item(kind, KEPT, cell).exists()))

    return Keeper(f"{kind.__name__.lower()} block", is_one)


def file_editor(
    kind: type[Seen],
    box: ui.Ref,
    edit: Callable[[Seen], nu.Nu],
    settings: Sequence[Setting] = (),
) -> nu.Nu:
    """The program of a Block over one item of ``kind``.

    Args:
        kind: The kind.
        box: All that it draws.
        edit: From the item to what draws and edits it, for as long as that runs.
        settings: As in :func:`~nuspace.std.blocks.editor.editor`.
    """

    def there(cell: nu.Ref) -> nu.Nu:
        # Nothing of one item stays for the next. The window may be gone by then.
        gone = nu.TryCatch(box.erase(), catch=nu.Noop())
        return nu.TryCatch(edit(item(kind, KEPT, cell)), finally_=gone)

    return editor(there, settings, keeper(kind))
