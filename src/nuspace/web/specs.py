"""The Specs endpoint: what the installed packages offer, scanned live through ``nustd.sys``.

The web device collects no specs at start and keeps no list of its own. It
scans when something first needs the listing (a tab's ``+`` popup and ``/``
menu), keeps the result as device state (:class:`Specs`, one per server),
and scans again when asked (the sidebar's reload chip, :func:`rescan`).
A scan reads the ``nuspace.extensions`` entry points (``EntryPoints``),
imports each target (``LoadEntryPoint``) and merges them by today's rules:
``<package>.<name>`` naming, the first to name a thing keeps it, a package
that fails to load skipped with a warning (:class:`~nuspace.specs.Registry`).

A rescan picks up packages installed or removed since the last; changed
code of a package already imported needs a restart (Python keeps the
module). A tab built after a rescan offers the new listing; a tab open
before it gets the new ``+`` list pushed (the sidebar's
``set_registered``).

The listing is only what the menus show. A create holds no spec: it finds
the one its name names when it runs (:func:`installed`), loading that
package's entry point then, and builds only that spec's install.
"""

from __future__ import annotations

import warnings
from typing import TYPE_CHECKING, Literal

import nu
import nustd.sys
from nu.lang import UNSET, Unset
from nuspace.errors import Missing
from nuspace.specs.registry import GROUP, Extension, Registry, RegistryWarning, qualified


if TYPE_CHECKING:
    from collections.abc import Sequence


__all__ = ["Specs", "installed", "listing", "rescan"]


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


def _held(specs: Specs, loaded: object) -> Registry:
    """Merge what one scan loaded, keep it as ``specs``' listing, and yield it.

    Raises:
        LookupError: The packages the space takes name one not installed.
    """
    pairs = []
    rows = loaded if isinstance(loaded, list) else []
    if specs.packages is not None:
        listed = {ep.name for ep, _ in rows}
        missing = [name for name in specs.packages if name not in listed]
        if missing:
            msg = f"No extension installed as {', '.join(map(repr, missing))}: see nuspace verse"
            raise LookupError(msg)
    for ep, value in rows:
        if isinstance(value, _Failed):
            msg = f"Extension {ep.name!r} failed to load: {value.error!r}"
            warnings.warn(msg, RegistryWarning, stacklevel=2)
            continue
        pairs.append((ep.name, value))
    specs.held = _merged(pairs, specs.packages)
    return specs.held


#: ``Held(specs, loaded)``: :func:`_held` as a term.
Held = nu.host(_held, name="SpecsHeld")

#: ``Failed(err)``: a caught import error, as the merge takes it.
Failed = nu.host(_Failed, name="SpecsFailed")


class Specs:
    """The device's listing: scanned on first need, kept, scanned again on :func:`rescan`.

    Args:
        packages: The packages whose extensions the space takes, by entry
            point name, the assembly's choice. None takes every installed one,
            ``()`` none. A scan raises ``LookupError`` when it names one not
            installed.
    """

    def __init__(self, packages: Sequence[str] | None = None) -> None:
        self.packages = None if packages is None else tuple(packages)
        self.held: Registry | None = None

    @property
    def registry(self) -> Registry:
        """The listing as it was last scanned. Raises before the first scan."""
        if self.held is None:
            msg = "no scan yet: run listing() or rescan() first"
            raise LookupError(msg)
        return self.held

    def scan(self) -> nu.Nu:
        """One scan as a term: list the group, import each target, merge, keep. Yields nothing.

        A target that fails to import is skipped with a warning, as today.
        """

        def body(loaded: nu.ObjectRef, merged: nu.ObjectRef) -> nu.Nu:
            def one(at: nu.Nu) -> nu.Nu:
                load = nu.let(
                    lambda v: loaded.set(nu.List(loaded) + nu.List.of(nu.List.of(at, v))),
                    v=nustd.sys.LoadEntryPoint(nustd.sys.PROCESS, at),
                )
                return nu.TryCatch(
                    load,
                    catch=lambda err: loaded.set(
                        nu.List(loaded) + nu.List.of(nu.List.of(at, Failed(err)))
                    ),
                )

            listed = nustd.sys.EntryPoints(GROUP)
            return nu.ForEachDo(listed, one) >> merged.set(Held(self, nu.list(loaded)))

        return nu.let(body, loaded=[], merged=None)

    def listing(self) -> nu.Nu:
        """Scan when nothing is held yet; else nothing. Read :attr:`registry` after."""
        return nu.Noop() if self.held is not None else self.scan()


def listing(specs: Specs) -> nu.Nu:
    """``specs``' listing ready, scanned on first need. Read ``specs.registry`` after."""
    return specs.listing()


def rescan(specs: Specs) -> nu.Nu:
    """Scan again, whatever is held. Read ``specs.registry`` after."""
    return specs.scan()


def _install(
    loaded: object,
    package: str,
    kind: str,
    name: str,
    parent: str,
    title: str | Unset,
    id_into: nu.Ref,
    name_into: nu.Ref,
) -> nu.Nu:
    """The install of spec ``name`` from ``package``'s loaded entry point, built now.

    The extension is qualified as a scan would (``<package>.<name>``), so
    what the install records is the registered name. ``kind`` is
    ``planes`` or ``cells``.
    """
    ext = loaded if isinstance(loaded, Extension) else loaded()  # type: ignore[operator]
    if not isinstance(ext, Extension):
        msg = f"Extension {package!r} is not an Extension: {type(ext).__name__}"
        raise Missing(msg)
    found = next((s for s in getattr(qualified(ext, package), kind) if s.name == name), None)
    if found is None:
        msg = f"no spec {name}"
        raise Missing(msg)
    return found.install(found, parent=parent, name=title, id_into=id_into, name_into=name_into)


#: ``Install(loaded, package, kind, name, parent, title, id_into, name_into)``: :func:`_install` as a term.
Install = nu.host(_install, name="SpecInstall")


def installed(
    kind: Literal["planes", "cells"],
    name: nu.StrArg,
    *,
    parent: nu.StrArg,
    title: nu.StrArg | Unset = UNSET,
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
            nu.Literal(id_into),
            nu.Literal(name_into),
        )
        missing = nu.Raise(nu.Str("no spec ") + nu.Str(name), exc_cls=Missing)
        return nu.IfDo(listed.len() == 0, missing, nu.MEval(carrier, validate=False))

    return nu.let(found, points=nustd.sys.entry_points(GROUP, name=package))
