"""What an op does with a cell it is given."""

from __future__ import annotations

import nu
from nu.lang import is_null
from nuspace.errors import Missing


__all__ = ["Given"]


@nu.host
def Given(cell: object) -> object:  # noqa: N802
    """``cell`` as it is, refused when it is NULL: a ``Cell`` that leads nowhere.

    Raises:
        Missing: Says where the cell was looked for.
    """
    if is_null(cell):
        msg = f"no cell {cell.hint}"
        raise Missing(msg)
    return cell
