"""Making nodes from specs: :func:`install`, the one way in, and :func:`autoseed`.

A spec's ``install`` makes what the spec stands for. The caller here only
places it, mints the id when none is given, and records the spec on the
node it asked for, so no install has to remember to.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nustd.kv
from nuspace.shapes.space import Space
from nuspace.utils import MintId

from .registry import registered_name
from .specs import PlaneSpec


if TYPE_CHECKING:
    from .specs import CellSpec


__all__ = ["autoseed", "install", "recorded"]


def recorded(nid: nu.StrArg, spec: str) -> nu.Nu:
    """Node ``nid`` recorded as made from ``spec``, when it exists and records none yet. Bare op.

    ``Node.spec`` and ``Space.indexes.by_spec[spec]``. A node missing, or
    one that records a spec already, is left as it is.
    """
    row = Space.nodes[nid]
    fresh = Space.nodes.contains(nid).and_(nu.Str(row.spec.fallback("")) == "")
    return nu.IfDo(fresh, row.spec.set(spec) >> Space.indexes.by_spec[spec].ids.set_item(nid, True))


def install(
    spec: PlaneSpec | CellSpec,
    *,
    id: nu.StrArg | None = None,
    parent: nu.StrArg | None = None,
    name: nu.StrArg | None = None,
    into: nu.Ref | None = None,
) -> nu.Nu:
    """Run ``spec``'s install, then record the spec on the node it made. Runs on its own.

    No placement at all (seeding, :func:`autoseed`): the install places
    and dedups as it likes, and nothing is recorded here. With a
    ``parent``, the id is minted when absent; ``spec.install(spec, id=,
    parent=, name=)`` runs, then node ``id``, when it was made, records the
    spec's registered name (:func:`recorded`), and ``into`` is set to the
    id. That the install made node ``id`` is a convention, not checked.

    Args:
        spec: A PlaneSpec (makes a plane in ``parent``) or a CellSpec
            (makes a cell in plane ``parent``).
        id: The node's id. Minted when absent and ``parent`` is given.
        parent: The plane it goes in.
        name: A name the caller really wants. None or ``""``: none, the
            install names it (a generated name, or its own).
        into: A ref set to the id once made.

    Raises:
        TypeError: ``into`` with no placement, at build.
    """
    if id is None and parent is None and name is None:
        if into is not None:
            msg = "specs.install with into= takes a parent"
            raise TypeError(msg)
        return spec.install(spec, id=None, parent=None, name=None)
    made = registered_name(spec)

    # The id and the parent ride the frame: an install nested in another reads
    # its own, not the outer's. The name stays a term, read where the install
    # reads it (a free name is read in its commit).
    def placed(nid: nu.ObjectRef, under: nu.ObjectRef) -> nu.Nu:
        at = nu.Str(nid)
        steps = spec.install(
            spec, id=at, parent=None if parent is None else nu.Str(under), name=name
        ) >> nustd.kv.atomic(recorded(at, made))
        # A kv ref (a device's Conn row) is its own commit; atomic passes a mem ref through.
        return steps if into is None else steps >> nustd.kv.atomic(into.set(at))

    prefix = "p" if isinstance(spec, PlaneSpec) else "c"
    return nu.let(
        placed,
        nid=MintId(prefix) if id is None else id,
        under="" if parent is None else parent,
    )


def autoseed() -> nu.Nu:
    """Every installed autoseed spec's install, in registration order, with no placement. At a space's init only.

    The hook the assemblies run when they make a space, after the stores'
    and the devices' inits; never at open.
    """
    from .registry import _installed

    seeded = [install(s) for s in _installed().registry.planes.values() if s.autoseed]
    return nu.Sequential(*seeded) if seeded else nu.Noop()
