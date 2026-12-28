"""Where things lie in a space.

::

    my-space/
    ├── .nuspace/           the stores
    └── specs/              only if you make it
        ├── space.py        SPECS and RECIPES
        └── space-0.dist-info/entry_points.txt      written here

Plain Python, as it runs before there is a program.
"""

from __future__ import annotations

import shlex
import sys
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from pathlib import Path


__all__ = ["OldSpace", "check_not_old", "data_dir", "find_own_specs", "is_space", "nearest_space"]


#: What a space of an older nuspace has in its data dir, one of these.
_OLD = ("meta.json", "store", "kernel.sqlite")

#: So nucell finds the Specs of the space as those of any package, with ids like ``space.chart``.
_ENTRY_POINTS = """\
[nucell.specs]
space = space:SPECS

[nucell.recipes]
space = space:RECIPES
"""


class OldSpace(Exception):  # noqa: N818 - a state, not an error kind
    """It is a space of an older nuspace. Nothing in it was changed."""


def data_dir(root: Path) -> Path:
    """Where the space at ``root`` keeps its data."""
    return root / ".nuspace"


def _is_old(root: Path) -> bool:
    return any((data_dir(root) / name).exists() for name in _OLD)


def is_space(root: Path) -> bool:
    """Whether there is a space at ``root``, an old one too. Settings of the user alone make none."""
    return (data_dir(root) / "store.db").is_file() or _is_old(root)


def nearest_space(start: Path) -> Path | None:
    """The nearest space at or above ``start``."""
    return next((root for root in (start, *start.parents) if is_space(root)), None)


def check_not_old(root: Path) -> None:
    """Refuse a space of an older nuspace. Reads only.

    Raises:
        OldSpace: It is one.
    """
    if _is_old(root):
        msg = (
            f"{root} is a space of an older nuspace, which this version can't open."
            f" Nothing was changed. Open it with: uvx nuspace@0.9.2 run {shlex.quote(str(root))}"
        )
        raise OldSpace(msg)


def find_own_specs(root: Path) -> None:
    """Have this process find the Specs in ``specs/space.py``, when there is one. Its workers do too."""
    specs = root / "specs"
    if not (specs / "space.py").is_file():
        return
    points = specs / "space-0.dist-info" / "entry_points.txt"
    if not points.is_file() or points.read_text() != _ENTRY_POINTS:
        points.parent.mkdir(exist_ok=True)
        points.write_text(_ENTRY_POINTS)
    # Last, so nothing in there hides a package.
    if str(specs) not in sys.path:
        sys.path.append(str(specs))
