"""Making nodes from specs: what ``nuspace.plane.add(spec=...)`` and ``nuspace.cell.add(spec=...)`` run.

PlaneSpec and CellSpec are two front doors over one mechanism: the node
op underneath (:mod:`nuspace.ops.node`) with the spec's fields.

:func:`add_cell` is a bare op made from a spec: the caller brackets it.
:func:`add_plane` is a wrapper, not a core op: it writes more than one
store, so it brackets each step itself and runs them in a row, one commit
each:

0. Before any bracket: every id minted, then every prog's fabrics worked
   out (:class:`~nuspace.ops.interactions.Fabrics` builds each prog), so
   no build runs inside a commit and a retried commit builds nothing.
1. Space: the plane, its cells, its child planes and theirs, the whole
   tree in one commit.
2. Web, when the spec has ``web=``: the plane's view.

A retried commit writes the same ids, and the later step names what the
first one made.

:func:`install` is a spec's install tree, and :func:`autoseed` runs every
installed autoseed spec's, at a space's init.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal

import nu
import nustd.kv
from nuspace.ops import node
from nuspace.ops.interactions import Fabrics
from nuspace.shapes.node import CELL, PLANE, ROOT
from nuspace.shapes.space import Space
from nuspace.utils import MintId

from .registry import cell_spec, plane_spec, registered_name, short_name


if TYPE_CHECKING:
    from .specs import CellSpec, PlaneSpec


__all__ = ["add_cell", "add_plane", "autoseed", "install"]


class _Minted(nu.Shape):
    """What the spec ops work out before any bracket, under names fixed at build.

    ``ids``: the minted ids. ``fabrics``: each prog's fabrics.
    """

    ids = nu.DictRef.slot(str)
    fabrics = nu.DictRef.slot(list)


def _icon(icon: str) -> str:
    """A spec's icon as a node stores it: a bare name is a lucide one."""
    if not icon or ":" in icon:
        return icon
    return f"lucide:{icon}"


class _Tree:
    """One spec tree laid out at build: the mints, the analyses, the writes per store."""

    def __init__(self) -> None:
        self.mints: list[nu.Nu] = []
        self.analyses: list[nu.Nu] = []
        self.space: list[nu.Nu] = []
        self.web: list[nu.Nu] = []

    def minted(self, prefix: str, given: nu.StrArg | None = None) -> nu.Str:
        """A fresh slot holding ``given``, or an id minted under ``prefix``."""
        slot = _Minted.ids[f"{prefix}{len(self.mints)}"]
        self.mints.append(slot.set(MintId(prefix) if given is None else given))
        return nu.Str(slot)

    def analysed(self, source: str, container: nu.StrArg, nid: nu.Str) -> nu.Nu:
        """A fresh slot holding the fabrics ``source`` uses as node ``nid`` in ``container``."""
        slot = _Minted.fabrics[f"f{len(self.analyses)}"]
        self.analyses.append(slot.set(Fabrics(source, container, nid)))
        return slot

    def lay(
        self,
        spec: PlaneSpec,
        pid: nu.Str,
        *,
        parent: nu.StrArg,
        name: nu.StrArg,
        before: nu.StrArg | None = None,
        after: nu.StrArg | None = None,
        origin: Literal["", "spec", "system"] = "",
    ) -> None:
        """``spec``'s plane at ``pid``, its cells, then its child planes, each under its own minted id."""
        self.space.append(
            node.add(
                PLANE,
                parent,
                spec.prog,
                id=pid,
                name=name,
                before=before,
                after=after,
                icon=_icon(spec.icon),
                classes=spec.classes,
                spec=registered_name(spec),
                meta=dict(spec.meta),
                fabrics=self.analysed(spec.prog, parent, pid),
                origin=origin,
            )
        )
        for cs in spec.cells:
            cid = self.minted("c")
            self.space.append(
                node.add(
                    CELL,
                    pid,
                    cs.source,
                    id=cid,
                    name=short_name(cs.name),
                    classes=cs.classes,
                    fabrics=self.analysed(cs.source, pid, cid),
                    origin="spec",
                )
            )
        if spec.web is not None:
            self.web.append(_web_row(pid, spec))
        for child in spec.planes:
            self.lay(child, self.minted("p"), parent=pid, name=child.label)


def _web_row(pid: nu.Str, spec: PlaneSpec) -> nu.Nu:
    """The plane's view, from ``spec.web``: ``nuspace.web.set_view``, how the plane shows on the web.

    Imported here, not at the top, so core loads without the web device.
    """
    from nuspace.web import ops as web

    flags = spec.web
    return web.set_view(
        pid,
        editable=flags.editable,  # type: ignore[union-attr]
        width=flags.width,  # type: ignore[union-attr]
    )


def add_plane(
    spec: PlaneSpec | str,
    id: nu.StrArg | None = None,
    *,
    parent: nu.StrArg = ROOT,
    before: nu.StrArg | None = None,
    after: nu.StrArg | None = None,
    name: nu.StrArg | None = None,
    into: nu.Ref | None = None,
    origin: Literal["", "spec", "system"] = "",
) -> nu.Nu:
    """Make a plane from a spec: the plane, its cells in order, its child planes under it.

    What ``nuspace.plane.add(parent, spec=...)`` runs. A wrapper that
    brackets itself, run it on its own: first every id and every prog's
    fabrics, outside any bracket, then up to two commits in a row, Space
    (the whole tree), then the view when the spec has ``web=``. A
    failure in the first leaves nothing; one in the later step leaves the
    tree without its view. Each node records the spec it was made from
    (``spec``, and ``Space.indexes.by_spec``). Cost: O(spec size).

    Args:
        spec: The spec, or its registered name (``nudemos.movies``).
        id: The top plane's id. Minted when absent; the rest always mint.
        parent: The plane it goes in.
        before: A child of ``parent`` to place it before.
        after: A child of ``parent`` to place it after. Neither: the end.
        name: Its name. Absent: the spec's label when it is free in
            ``parent``, else a generated one.
        into: A ref set to the top plane's id, once the Space commit landed.
        origin: What made it, for telemetry: ``system`` for an install tree.

    Raises:
        Missing: No spec of that name (at build), no parent or anchor.
        Removed: The parent or the anchor is removed.
        Exists: The id is taken, or a name in its plane.
        Refused: An anchor that is not a child of ``parent``, a bad name.
    """
    found = plane_spec(spec) if isinstance(spec, str) else spec
    tree = _Tree()
    top = tree.minted("p", id)
    tree.lay(
        found,
        top,
        parent=parent,
        name=node.free_name(parent, found.label) if name is None else name,
        before=before,
        after=after,
        origin=origin,
    )
    # Mints first: an analysis is offered its node's and plane's ids.
    steps = [*tree.mints, *tree.analyses, nustd.kv.atomic(nu.Sequential(*tree.space))]
    if into is not None:
        # A kv ref (a device's Conn row) is its own commit; atomic passes a mem ref through.
        steps.append(nustd.kv.atomic(into.set(top)))
    if tree.web:
        steps.append(nustd.kv.atomic(nu.Sequential(*tree.web)))
    return nu.let(_Minted, nu.Sequential(*steps), ids=nu.Dict.of(), fabrics=nu.Dict.of())


def _more(own: tuple[str, ...], added: tuple[str, ...] | list[str]) -> list[str]:
    """A spec's classes with ``added`` after them, each once."""
    return list(dict.fromkeys((*own, *added)))


def add_cell(
    plane: nu.StrArg,
    spec: CellSpec | str,
    *,
    id: nu.StrArg | None = None,
    name: nu.StrArg | None = None,
    before: nu.StrArg | None = None,
    after: nu.StrArg | None = None,
    classes: tuple[str, ...] | list[str] = (),
    fabrics: list[str] | nu.Nu | None = None,
    into: nu.Ref | None = None,
) -> nu.Nu:
    """Add a cell from a spec: its source as the prog, its classes, its short name as the name.

    What ``nuspace.cell.add(plane, spec=...)`` runs: the node op with the
    spec's fields. The cell records the name the spec registers under
    (``nuverse.slider``) as ``spec``, and in ``Space.indexes.by_spec``. A
    bare op: the caller brackets it. Cost: O(depth), about 20 keys.

    Its first step mints the id and works out the fabrics, then the node op
    takes them. That step reads no store key, so ``bracketed`` puts no
    bracket on it and under ``atomic`` it runs before the commit opens. A
    retried ``atomic`` repeats it; a caller that retries or brackets more
    than this op passes ``fabrics=`` instead.

    Args:
        plane: The plane it goes in.
        spec: The spec, or its registered name.
        id: Its id. Minted when absent.
        name: Its name. Absent: the spec's short name when it is free in
            the plane, else a generated one.
        before: A cell of the plane to place it before.
        after: A cell of the plane to place it after. Neither: the end.
        classes: More classes on top of the spec's (eg ``web`` for a cell
            added from a tab), each kept once, the spec's first.
        fabrics: The fabrics the spec's source uses, worked out already
            (see :func:`nuspace.cell.add`). Absent: worked out first.
        into: A ref set to the id in the same commit.

    Raises:
        Missing: No spec of that name (at build), no plane or anchor.
        Removed: The plane or the anchor is removed.
        Exists: The id is taken, or the name given.
        Refused: An anchor on another plane.
    """
    found = cell_spec(spec) if isinstance(spec, str) else spec
    minted = _Minted.ids["c"]
    cid = nu.Str(minted)
    first: list[nu.Nu] = [minted.set(MintId("c") if id is None else id)]
    if fabrics is None:
        fabrics = _Minted.fabrics["c"]
        first.append(fabrics.set(Fabrics(found.source, plane, cid)))
    made = node.add(
        CELL,
        plane,
        found.source,
        id=cid,
        before=before,
        after=after,
        name=node.free_name(plane, short_name(found.name)) if name is None else name,
        classes=_more(found.classes, classes),
        spec=registered_name(found),
        fabrics=fabrics,
        into=into,
    )
    return nu.let(_Minted, nu.Sequential(*first, made), ids=nu.Dict.of(), fabrics=nu.Dict.of())


def install(
    spec: PlaneSpec,
    *,
    id: nu.StrArg | None = None,
    parent: nu.StrArg | None = None,
    name: nu.StrArg | None = None,
) -> nu.Nu:
    """``spec``'s install tree: its own (``spec.install``), else the default.

    Two callers. Seeding (:func:`autoseed`) gives no placement. The web's
    ``+`` gives one: the id the browser minted (it opens the plane at once),
    the plane it was asked under, and the name typed (None for the spec's
    label when free). A custom tree is called ``spec.install(spec, id=,
    parent=, name=)``: it places and dedups as it likes, and makes its plane
    under ``id`` when it makes one, so the browser finds it.

    The default, with no placement, puts the plane under root, named by its
    label, unless root holds that name already: safe to run again, told to
    telemetry as made by the system. With a placement it makes the plane
    there, as a bare ``plane.add(spec=)`` does. Runs on its own (its add
    brackets itself).
    """
    if spec.install is not None:
        return spec.install(spec, id=id, parent=parent, name=name)
    if id is None and parent is None and name is None:
        free = Space.indexes.by_name[ROOT].ids.get_item(spec.label, "") == ""
        return nu.IfDo(
            nustd.kv.atomic(free),
            add_plane(spec, parent=ROOT, name=spec.label, origin="system"),
        )
    return add_plane(spec, id, parent=ROOT if parent is None else parent, name=name)


def autoseed() -> nu.Nu:
    """Every installed autoseed spec's install tree, in registration order. At a space's init only.

    The hook the assemblies run when they make a space, after the stores'
    and the devices' inits; never at open.
    """
    from .registry import _installed

    seeded = [install(s) for s in _installed().registry.planes.values() if s.autoseed]
    return nu.Sequential(*seeded) if seeded else nu.Noop()
