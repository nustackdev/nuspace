"""The plane a space opens on: the newest made from a spec, made from it when there is none.

What ``local.web(plane=...)`` and ``local.run(plane=...)`` open the tab on,
and what ``nuspace run --with`` names. Ops on the bound stores, the same
body an ``open`` would run, so it works wherever the stores are bound.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nuspace
from nu.lang import UNSET
from nuspace.ops.brackets import atomic
from nuspace.shapes import ROOT, Space
from nuspace.specs import plane_spec, registered_name


if TYPE_CHECKING:
    from nuspace.specs import PlaneSpec


__all__ = ["found", "plane_of"]


def found(spec: PlaneSpec | str) -> PlaneSpec:
    """``spec``, or the spec registered under that name.

    Raises:
        Missing: No plane spec of that name.
    """
    return plane_spec(spec) if isinstance(spec, str) else spec


def plane_of(spec: PlaneSpec, plane: nu.Ref) -> nu.Nu:
    """``plane`` set to the spec's newest plane, installed under root first when there is none.

    The newest is the last of ``Space.indexes.by_spec[spec].ids``, one
    seek. Removed, or never made, the spec's install runs under root (its
    own commits) and sets ``plane`` to the id it made. So the next open
    with the same spec finds the same plane, with what was done to it.
    ``plane`` is a ref in memory: the install sets it in its own commit.
    """
    newest = Space.indexes.by_spec[registered_name(spec)].ids.last(default="")
    # No newest yet is "": check it before it becomes a cell, "@" alone is no path.
    held = nu.Str(plane)
    gone = nu.Bool(nu.If(held == "", True, nuspace.cell.exists(nuspace.Cell.from_id(held)).not_()))
    made = spec.install(spec, parent=ROOT, name=UNSET, id_into=plane, name_into=UNSET)
    return plane.set(atomic(newest)) >> nu.IfDo(atomic(gone), made)
