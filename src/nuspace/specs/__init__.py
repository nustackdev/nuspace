"""``nuspace.specs``: the recipes planes and cells are made from, and what a package plugs in.

- :mod:`.specs`: one spec per extension point, plain data.
  :class:`PlaneSpec`, what ``+`` creates (with :class:`WebOptions` when it
  shows on the web), :class:`CellSpec`, what ``/`` inserts, and
  :class:`ContentSpec`, a content kind cells keep items of.
- :mod:`.registry`: :class:`Extension`, a package's bundle of them, found
  through the ``nuspace.extensions`` entry point group and nowhere else,
  and the merged :class:`Registry` a space opens with. Any process finds an
  installed spec or content kind by its name (:func:`plane_spec`,
  :func:`cell_spec`, :func:`content_spec`).
- :mod:`.ops`: making nodes from specs, behind ``nuspace.plane.add(spec=)``
  and ``nuspace.cell.add(spec=)``; :func:`install`, a spec's install tree,
  and :func:`autoseed`, run at a space's init.
"""

# Last: the ops import nuspace.ops, which reads the registry above.
from .ops import autoseed, install
from .registry import (
    GROUP,
    Extension,
    Registry,
    RegistryWarning,
    cell_spec,
    content_spec,
    content_specs,
    discover,
    kind_name,
    plane_spec,
    qualified,
    registered_name,
    short_name,
    space_registry,
)
from .specs import CellSpec, ContentSpec, PlaneSpec, WebOptions


__all__ = [
    "GROUP",
    "CellSpec",
    "ContentSpec",
    "Extension",
    "PlaneSpec",
    "Registry",
    "RegistryWarning",
    "WebOptions",
    "autoseed",
    "cell_spec",
    "content_spec",
    "content_specs",
    "discover",
    "install",
    "kind_name",
    "plane_spec",
    "qualified",
    "registered_name",
    "short_name",
    "space_registry",
]
