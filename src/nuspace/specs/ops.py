"""Seeding from specs: :func:`autoseed`.

A spec's ``install`` is the one way to make what it stands for, called
directly: ``spec.install(spec, parent=, name=, id_into=, name_into=)``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
from nu.lang import UNSET


if TYPE_CHECKING:
    from .specs import PlaneSpec


__all__ = ["autoseed"]


def _autoseeded() -> list[str]:
    """The registered names of every installed autoseed plane spec, in registration order, read now."""
    from .registry import _installed

    return [name for name, spec in _installed().registry.planes.items() if spec.autoseed]


def _seed(name: str) -> nu.Nu:
    """The install of the installed plane spec ``name``, with no placement, built now."""
    from .registry import plane_spec

    spec: PlaneSpec = plane_spec(name)
    return spec.install(spec, parent=UNSET, name=UNSET, id_into=UNSET, name_into=UNSET)


#: ``Autoseeded()``: :func:`_autoseeded` as a query, asked when the term runs.
Autoseeded = nu.host(_autoseeded, name="Autoseeded")

#: ``Seed(name)``: :func:`_seed` as a query yielding the install's term.
Seed = nu.host(_seed, name="SpecSeed")


def autoseed() -> nu.Nu:
    """Every installed autoseed spec's install, in registration order, with no placement. At a space's init only.

    The hook the assemblies run when they make a space, after the stores'
    and the devices' inits; never at open. Which specs autoseed is read
    from the installed extensions when this runs, and each spec's install
    is built then, by its name, and run in place (``nu.MEval``, same ctx).
    Specs are trusted code: their installs are not validated.
    """
    return nu.ForEachDo(Autoseeded(), lambda name: nu.MEval(Seed(name), validate=False))
