"""The Specs endpoint: what the installed packages offer, scanned live through ``nustd.sys``, held as data.

The web device collects no specs at build and keeps no Python list of its
own. Its driver scans as it starts (:func:`scan`): it reads the
``nuspace.extensions`` entry points (``EntryPoints``), imports each target
(``LoadEntryPoint``) and merges them by today's rules: ``<package>.<name>``
naming, the first to name a thing keeps it, a package that fails to load
skipped with a warning (:class:`~nuspace.specs.Registry`). What it keeps is
plain data, the listing, at ``Conn.listing``::

    packages      the packages the space takes, None for every installed one
    cells         the ``/`` menu's entries, ``{name, label, group, icon,
                  description, tags}`` in registry order
    planes        the ``+`` popup's entries, the same fields
    cell_labels   a CellSpec's label by registered name
    cell_icons    a CellSpec's icon by registered name
    plane_labels  a PlaneSpec's label by registered name

Every tab reads it when it runs (:func:`held`): its menus, and the labels
and icons a cell's or a plane's info names its spec by. The sidebar's
reload chip scans again (:func:`rescan`, the same packages) and writes the
new listing: every open tab hears it and ships its menus again. A rescan
picks up packages installed or removed since the last; changed code of a
package already imported needs a restart (Python keeps the module).

The listing is only what the menus show. A create holds no spec: it finds
the one its name names when it runs (:func:`installed`), loading that
package's entry point then, and builds only that spec's install.
"""

from __future__ import annotations

import warnings
from typing import TYPE_CHECKING, Any, Literal

import nu
import nustd.sys
from nu.lang import UNSET, Unset
from nuspace.errors import Missing
from nuspace.ops.brackets import atomic
from nuspace.specs.registry import (
    GROUP,
    Extension,
    Registry,
    RegistryWarning,
    qualified,
    registered_name,
)

from ..shapes import Conn


if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from nuspace.specs import CellSpec, PlaneSpec


__all__ = [
    "EMPTY",
    "entries",
    "held",
    "installed",
    "listing",
    "registry",
    "rescan",
    "scan",
]


#: The listing before any scan: nothing offered, every installed package taken.
EMPTY: dict[str, Any] = {
    "packages": None,
    "cells": [],
    "planes": [],
    "cell_labels": {},
    "cell_icons": {},
    "plane_labels": {},
}


def entries(specs: Iterable[PlaneSpec | CellSpec]) -> list[dict]:
    """The menu entries of ``specs``, ``{name, label, group, icon, description, tags}`` in order.

    The browser reads the tags: the first CellSpec tagged
    ``default-for-<class>`` is what typing creates for that class.
    """
    return [
        {
            "name": registered_name(s),
            "label": s.label,
            "group": s.group,
            "icon": s.icon,
            "description": s.description,
            "tags": list(s.tags),
        }
        for s in specs
    ]


def _merged(loaded: Sequence[tuple[str, object]], packages: Sequence[str] | None) -> Registry:
    """The loaded entry points as one registry: today's naming and clash rule, warnings included."""
    found: dict[str, Extension] = {}
    for package, value in loaded:
        if packages is not None and package not in packages:
            continue
        try:
            ext = value if isinstance(value, Extension) else value()  # type: ignore[operator]
        except Exception as exc:  # A broken extension must not stop the listing
            warnings.warn(
                f"Extension {package!r} failed to load: {exc!r}", RegistryWarning, stacklevel=2
            )
            continue
        if not isinstance(ext, Extension):
            msg = f"Extension {package!r} is not an Extension: {type(ext).__name__}"
            warnings.warn(msg, RegistryWarning, stacklevel=2)
            continue
        if package in found:
            msg = f"Extension {package!r} is installed twice: the first is kept"
            warnings.warn(msg, RegistryWarning, stacklevel=2)
            continue
        found[package] = qualified(ext, package)
    return Registry.merge(found)


class _Failed:
    """A target that failed to import, held for the merge to warn about."""

    __slots__ = ("error",)

    def __init__(self, error: object) -> None:
        self.error = getattr(error, "exception", error)


def _registry(packages: Sequence[str] | None, loaded: object) -> Registry:
    """Merge what one scan loaded, for ``packages`` (None: every one).

    Raises:
        LookupError: ``packages`` names one not installed.
    """
    taken = None if packages is None else tuple(packages)
    rows = loaded if isinstance(loaded, list) else []
    if taken is not None:
        listed = {ep.name for ep, _ in rows}
        missing = [name for name in taken if name not in listed]
        if missing:
            msg = f"No extension installed as {', '.join(map(repr, missing))}: see nuspace verse"
            raise LookupError(msg)
    pairs = []
    for ep, value in rows:
        if isinstance(value, _Failed):
            msg = f"Extension {ep.name!r} failed to load: {value.error!r}"
            warnings.warn(msg, RegistryWarning, stacklevel=2)
            continue
        pairs.append((ep.name, value))
    return _merged(pairs, taken)


def _listing(packages: Sequence[str] | None, reg: Registry) -> dict[str, Any]:
    """``reg`` as the listing: plain data, what the tabs read (see the module)."""
    cells, planes = list(reg.cells.values()), list(reg.planes.values())
    return {
        "packages": None if packages is None else list(packages),
        "cells": entries(cells),
        "planes": entries(planes),
        "cell_labels": {registered_name(s): s.label for s in cells},
        "cell_icons": {registered_name(s): s.icon or "" for s in cells},
        "plane_labels": {registered_name(s): s.label for s in planes},
    }


#: ``Merged(packages, loaded)``: :func:`_registry` as a term.
Merged = nu.host(_registry, name="SpecsMerged")

#: ``Listed(packages, registry)``: :func:`_listing` as a term.
Listed = nu.host(_listing, name="SpecsListed")

#: ``Failed(err)``: a caught import error, as the merge takes it.
Failed = nu.host(_Failed, name="SpecsFailed")


def _loaded() -> nu.List:
    """Every entry point of the group, each ``[entry point, its target imported]``, read now.

    A target that fails to import is held as the failure, for the merge to
    warn about and skip.
    """

    def one(at: nu.Nu) -> nu.Nu:
        pair = nu.List.of(at, nustd.sys.load_entry_point(at))
        return nu.TryCatch(pair, catch=lambda err: nu.List.of(at, Failed(err)))

    return nu.List(nustd.sys.entry_points(GROUP)).iter().map(one).to_list()


def registry(packages: nu.ListArg[str] | nu.NoneArg = None) -> nu.Nu:
    """One scan, yielding the merged :class:`~nuspace.specs.Registry`: the specs themselves.

    Args:
        packages: The packages whose extensions the space takes, by entry
            point name. None takes every installed one, ``[]`` none.

    Raises:
        LookupError: (when it runs) ``packages`` names one not installed.
    """
    return Merged(packages, _loaded())


def listing(packages: nu.ListArg[str] | nu.NoneArg = None) -> nu.Nu:
    """One scan, yielding the listing: the plain data the tabs read (see the module).

    Args:
        packages: As :func:`registry`.

    Raises:
        LookupError: (when it runs) ``packages`` names one not installed.
    """

    def listed(taken: nu.ObjectRef) -> nu.Nu:
        return Listed(taken, registry(taken))

    return nu.let(listed, taken=packages)


def scan(packages: nu.ListArg[str] | nu.NoneArg = None) -> nu.Nu:
    """Scan, then hold the listing at ``Conn.listing``: one Conn commit, after the imports.

    Every open tab hears the write and ships its menus again.

    Args:
        packages: As :func:`registry`.

    Raises:
        LookupError: (when it runs) ``packages`` names one not installed;
            nothing is written.
    """
    return nu.let(lambda got: atomic(Conn.listing.set(got)), got=listing(packages))


def held() -> nu.Dict:
    """The listing as last scanned, :data:`EMPTY` before any scan. Bare read: the caller brackets."""
    return nu.Dict(Conn.listing.fallback(EMPTY))


def rescan() -> nu.Nu:
    """Scan again, for the packages the listing held was scanned for, and hold the new one."""
    return scan(nu.Dict(atomic(held())).get_item("packages", None))


def _install(
    loaded: object,
    package: str,
    kind: str,
    name: str,
    parent: str,
    title: str | Unset,
    before: str,
    after: str,
    id_into: nu.Ref,
    name_into: nu.Ref,
) -> nu.Nu:
    """The install of spec ``name`` from ``package``'s loaded entry point, built now.

    The extension is qualified as a scan would (``<package>.<name>``), so
    what the install records is the registered name. ``kind`` is
    ``planes`` or ``cells``. An anchor, ``before`` or ``after`` (``""``
    for none), is handed to the install only when given, so the thing lands
    there in the install's own commit; an install that takes no anchor
    still serves an append.
    """
    ext = loaded if isinstance(loaded, Extension) else loaded()  # type: ignore[operator]
    if not isinstance(ext, Extension):
        msg = f"Extension {package!r} is not an Extension: {type(ext).__name__}"
        raise Missing(msg)
    found = next((s for s in getattr(qualified(ext, package), kind) if s.name == name), None)
    if found is None:
        msg = f"no spec {name}"
        raise Missing(msg)
    anchor = {k: v for k, v in (("before", before), ("after", after)) if v}
    return found.install(
        found, parent=parent, name=title, id_into=id_into, name_into=name_into, **anchor
    )


#: ``Install(loaded, package, kind, name, parent, title, before, after, id_into, name_into)``: :func:`_install` as a term.
Install = nu.host(_install, name="SpecInstall")


def installed(
    kind: Literal["planes", "cells"],
    name: nu.StrArg,
    *,
    parent: nu.StrArg,
    title: nu.StrArg | Unset = UNSET,
    before: nu.StrArg = "",
    after: nu.StrArg = "",
    id_into: nu.Ref,
    name_into: nu.Ref,
) -> nu.Nu:
    """The install of the spec ``name`` names, found, built and run only when this runs.

    Nothing is held: the package is read off the name (``nudemos.design``
    is ``nudemos``'s ``design``), its entry point listed and loaded then
    (``nustd.sys``), so a package installed since start is found too. A
    spec's install can be a big tree, so a create arm never holds one per
    spec: it is built from the loaded spec, compiled and run in place
    (``nu.MEval``, same ctx, so ``id_into`` and ``name_into`` are the
    caller's frame refs). Specs are trusted code: not validated.

    Args:
        kind: ``planes`` or ``cells``, the extension's list to look in.
        name: The spec's registered name. Unknown raises ``Missing``.
        parent: The plane it goes under.
        title: The name wanted, ``""`` for the install's own. Unset: no
            name passed (a cell's install names it).
        before: The sibling it lands before, ``""`` for none. Given, the
            install takes it (``before=``) and places it in its own commit.
        after: The sibling it lands after, ``""`` for none. At most one of the two.
        id_into: Set to what it made.
        name_into: Set to what it is called.
    """
    package = nu.Str(name).split(".", 1)[0]

    def found(points: nu.ObjectRef) -> nu.Nu:
        listed = nu.List(points)
        # The refs go in as Literals: a Ref in a child slot would be read, not pointed at.
        carrier = Install(
            nustd.sys.load_entry_point(listed[0]),
            package,
            kind,
            nu.Str(name),
            nu.Str(parent),
            title if title is UNSET else nu.Str(title),
            nu.Str(before),
            nu.Str(after),
            nu.Literal(id_into),
            nu.Literal(name_into),
        )
        missing = nu.Raise(nu.Str("no spec ") + nu.Str(name), exc_cls=Missing)
        return nu.IfDo(listed.len() == 0, missing, nu.MEval(carrier, validate=False))

    return nu.let(found, points=nustd.sys.entry_points(GROUP, name=package))
