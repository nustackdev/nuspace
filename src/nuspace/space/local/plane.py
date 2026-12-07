"""The plane a space opens on: the newest made from a spec, made from it when there is none.

What ``local.web(plane=...)`` and ``local.run(plane=...)`` open the tab on,
and what ``nuspace run --with`` names. Ops on the bound stores, the same
body an ``open`` would run, so it works wherever the stores are bound.

A spec is named, or held. A name is a value: the installed spec it names is
found when the term runs, its package's entry point loaded then, and its
install built and run in place (``nuspace.web.specs.installed``), so a name
no package adds is ``Missing`` at run. A spec held is code, its install
called when the tree is built, as any install tree is.
"""

from __future__ import annotations

import nu
import nuspace
from nu.lang import UNSET
from nuspace.ops.brackets import atomic
from nuspace.shapes import ROOT, Space
from nuspace.specs import PlaneSpec, registered_name


__all__ = ["found", "plane_of"]


def found(spec: PlaneSpec | nu.StrArg) -> PlaneSpec | nu.StrArg:
    """``spec`` as :func:`plane_of` takes it: a spec, or a registered name looked up when it runs.

    Nothing is looked up here: a name no installed package adds is
    ``Missing`` when :func:`plane_of` runs.
    """
    return spec


def _made(spec: PlaneSpec | nu.StrArg, plane: nu.Ref) -> nu.Nu:
    """The spec's install under root, ``plane`` set to the id it made."""
    if isinstance(spec, PlaneSpec):
        # A spec held is code: its install is built here, once.
        return spec.install(spec, parent=ROOT, name=UNSET, id_into=plane, name_into=UNSET)
    from nuspace.web.specs import installed

    return nu.let(
        lambda called: installed("planes", spec, parent=ROOT, id_into=plane, name_into=called),
        called="",
    )


def plane_of(spec: PlaneSpec | nu.StrArg, plane: nu.Ref) -> nu.Nu:
    """``plane`` set to the spec's newest plane, installed under root first when there is none.

    The newest is the last of ``Space.indexes.by_spec[spec].ids``, one
    seek. Removed, or never made, the spec's install runs under root (its
    own commits) and sets ``plane`` to the id it made. So the next open
    with the same spec finds the same plane, with what was done to it.
    ``plane`` is a ref in memory: the install sets it in its own commit.

    Args:
        spec: A plane spec, or its registered name (``nudemos.movies``), a
            value read when this runs.
        plane: Set to the plane's id.

    Raises:
        Missing: (at run) No installed plane spec of the name ``spec``,
            when there is no plane of it yet.
    """
    name = registered_name(spec) if isinstance(spec, PlaneSpec) else spec
    newest = Space.indexes.by_spec[name].ids.last(default="")
    # No newest yet is "": check it before it becomes a cell, "@" alone is no path.
    held = nu.Str(plane)
    gone = nu.Bool(nu.If(held == "", True, nuspace.cell.exists(nuspace.Cell.from_id(held)).not_()))
    return plane.set(atomic(newest)) >> nu.IfDo(atomic(gone), _made(spec, plane))
