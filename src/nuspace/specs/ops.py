"""Seeding from specs: :func:`autoseed`.

A spec's ``install`` is the one way to make what it stands for, called
directly: ``spec.install(spec, parent=, name=, id_into=, name_into=)``.
"""

from __future__ import annotations

import nu
from nu.lang import UNSET


__all__ = ["autoseed"]


def autoseed() -> nu.Nu:
    """Every installed autoseed spec's install, in registration order, with no placement. At a space's init only.

    The hook the assemblies run when they make a space, after the stores'
    and the devices' inits; never at open.
    """
    from .registry import _installed

    seeded = [
        s.install(s, parent=UNSET, name=UNSET, id_into=UNSET, name_into=UNSET)
        for s in _installed().registry.planes.values()
        if s.autoseed
    ]
    return nu.Sequential(*seeded) if seeded else nu.Noop()
