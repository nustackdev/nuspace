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
``set_registered``) and creates from it once it reconnects.
"""

from __future__ import annotations

import warnings
from typing import TYPE_CHECKING

import nu
import nustd.sys
from nuspace.specs.registry import GROUP, Extension, Registry, RegistryWarning, qualified


if TYPE_CHECKING:
    from collections.abc import Sequence


__all__ = ["Specs", "listing", "rescan"]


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
