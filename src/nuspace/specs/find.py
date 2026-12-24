"""Finding a Spec by its id, in the packages that are installed.

A package lists its Specs in a tuple and names it as an entry point::

    [project.entry-points."nuspace.specs"]
    nuverse = "nuverse.specs:SPECS"

The name of the entry point is the package in ``nuverse.agentic.simple``. It
has no dot. So every process with the same environment finds the same Specs.

Installed is what Python takes for it: a directory on ``sys.path`` with a
``<any>-0.dist-info/entry_points.txt`` in it. An editable install makes one, and
one written by hand does for a package under development.
"""

from __future__ import annotations

import functools
from importlib.metadata import entry_points
from typing import TYPE_CHECKING

from nuspace.errors import Exists, Missing, Refused
from nuspace.lang import is_spec_id

from .spec import Spec


if TYPE_CHECKING:
    from importlib.metadata import EntryPoint


__all__ = ["GROUP", "find_spec"]


#: The entry point group packages list their Specs under.
GROUP = "nuspace.specs"


def _load(point: EntryPoint) -> tuple[Spec, ...]:
    """The Specs that ``point`` lists."""
    specs = point.load()
    if not (isinstance(specs, tuple) and all(isinstance(spec, Spec) for spec in specs)):
        msg = f"{point.value} is not a tuple of Specs"
        raise Refused(msg)
    return specs


@functools.cache
def _listed(package: str) -> tuple[tuple[Spec, str], ...]:
    """The Specs of ``package``, each with where it is listed. Kept once all of it has loaded."""
    points = entry_points(group=GROUP, name=package)
    if not points:
        msg = f"no package {package} with Specs is installed"
        raise Missing(msg)
    return tuple((spec, point.value) for point in points for spec in _load(point))


def find_spec(id: str) -> Spec:
    """The Spec with this id. Loads its package, and no other, the first time.

    Raises:
        Missing: No such package, or it has no such Spec.
        Exists: Two Specs have the id.
        Refused: The package lists something else than Specs.
        Exception: Whatever the package raises when it is imported.
    """
    if not is_spec_id(id):
        msg = f"{id!r} is not the id of a Spec, <package>.<name>"
        raise Missing(msg)
    package, _, name = id.partition(".")
    found = [(spec, where) for spec, where in _listed(package) if spec.name == name]
    if not found:
        msg = f"the package {package} has no Spec {name}"
        raise Missing(msg)
    if len(found) > 1:
        both = " and ".join(f"{spec} in {where}" for spec, where in found)
        msg = f"more than one Spec is called {id}: {both}"
        raise Exists(msg)
    return found[0][0]
