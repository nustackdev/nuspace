"""System planes as the kernel and install trees make them: ``/.init`` seeded, others installed.

The kernel seeds ``/`` (core's init) and ``/.init`` only, and at boot runs
``/.init`` and nothing else (:func:`ensure`, :func:`start`, in its driver).
Every other system plane comes from an install tree that adds it under
root and puts it on ``/.init``'s boot list (:func:`install`): nuverse's
(``nuverse.system_planes``: the supervisor, the reactions, the home
indexer, the desk pruner).

A system plane is ``system`` (remove and transfer refuse it), dot-named
(the sidebar hides it) and holds cells whose progs are short shims: the
code lives in the package that installs it, the store holds the shim.
Its tree gives its prog (nuverse's give ``parallel.serve.async`` or
``parallel.once.async``); ``/.init``'s own fits one cell only.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
from nu.lang import UNSET, Unset
from nuspace import ops
from nuspace.cell import Cell
from nuspace.ops.brackets import atomic
from nuspace.shapes import ROOT, Space
from nuspace.shapes.node import PLANE
from nuspace.utils.fabrics import UI

from . import ops as _ops
from . import plane as _plane
from .shapes import NAME, boot_list, held_list


if TYPE_CHECKING:
    from collections.abc import Sequence


__all__ = ["INIT_ID", "START_BY", "ensure", "install", "plane_named", "start"]


#: ``/.init``'s id, fixed: the kernel's, never minted.
INIT_ID = "init"

#: What ``/.init``'s own run is recorded as ``by`` when :func:`start` asks for it.
START_BY = "host"

#: The class a drawing cell carries (``nuspace.web.selectors.CLASS``): its fabrics are ``["ui"]``.
_WEB = "web"

#: A system cell: ``(name, prog)``, or ``(name, prog, classes)``.
SystemCell = tuple[str, str] | tuple[str, str, "Sequence[str]"]


class _Plane(nu.Shape):
    """The id a system plane's add hands back, for its cells' adds."""

    id = nu.ObjectRef.slot()


def plane_named(name: str) -> nu.Str:
    """The id of root's child named ``name``, ``""`` when there is none. One point read."""
    names = Space.indexes.by_name[ROOT].ids
    return nu.Str(nu.If(names.exists(), names.get_item(name, ""), ""))


def _made(
    name: str,
    cells: Sequence[SystemCell],
    *,
    prog: str,
    spec: str = "",
    classes: Sequence[str] = (),
    skip_validation: nu.BoolArg = True,
    fixed: nu.StrArg | Unset = UNSET,
) -> nu.Nu:
    """A system plane under root and its cells, when root has no child of that name. One commit.

    Its id is minted, or ``fixed`` (``/.init``'s, the kernel's private path).
    Builtin progs: never validated, never built, their fabrics given (the
    plane's and a headless cell's ``[]``, a ``web`` cell's ``["ui"]``).
    """
    held = _Plane.id
    adds = ops.node.add(
        PLANE,
        ROOT,
        prog,
        name=name,
        system=True,
        spec=spec,
        classes=list(classes),
        fabrics=[],
        origin="system",
        id_into=held,
        skip_validation=skip_validation,
        _id=fixed,
    )
    for cell, source, *rest in cells:
        tags = list(rest[0]) if rest else []
        adds = adds >> ops.cell.add(
            nu.Str(held),
            source,
            name=cell,
            classes=tags,
            fabrics=[UI] if _WEB in tags else [],
            origin="system",
            skip_validation=skip_validation,
        )
    return atomic(nu.IfDo(plane_named(name) == "", nu.let(_Plane, adds, id="")))


def ensure() -> nu.Nu:
    """``/.init`` and its cell, then its boot and held lists, made where missing. What the kernel seeds.

    Idempotent: made only when root has no ``.init``, and what is there is
    left exactly as it is, the boot list included (it is data somebody may
    have edited). One commit, then one State commit.
    """
    made = _made(NAME, ((_plane.MAIN, _plane.CELL),), prog=_plane.PROG, fixed=INIT_ID)
    return made >> atomic(boot_list().init({}) >> held_list().init({}))


def install(
    name: str,
    cells: Sequence[SystemCell],
    *,
    prog: str,
    boot: bool = True,
    spec: str = "",
    classes: Sequence[str] = (),
    skip_validation: nu.BoolArg = True,
) -> nu.Nu:
    """A system plane's install tree: made under root where missing, then on the boot list.

    Safe to run again: an existing plane is left as it is and booting it
    again is fine. Needs ``/.init`` (the kernel's init).

    Args:
        name: Its name under root, dot-named so the sidebar hides it.
        cells: ``(name, prog)`` per cell, or ``(name, prog, classes)``. A
            cell classed ``web`` draws: its fabrics are ``["ui"]``, any
            other's ``[]``. Given, never worked out from the prog.
        prog: Its prog, mandatory as for every plane (eg nuverse's ``parallel.serve.async``).
        boot: Put it on ``/.init``'s boot list, so it runs in every open.
        spec: The registered name of the spec it is made from, recorded on
            its node (``Node.spec``). None when absent.
        classes: The plane's classes. Its fabrics are ``[]``: headless.
        skip_validation: True, or a term yielding it. Builtin code: True,
            no prog is built or validated. False validates every prog as a
            user's write does.
    """
    made = _made(
        name, cells, prog=prog, spec=spec, classes=classes, skip_validation=skip_validation
    )
    if not boot:
        return made
    return made >> atomic(_ops.boot(plane_named(name), exists_ok=True))


def start(*, by: nu.StrArg = START_BY) -> nu.Nu:
    """A run of ``/.init`` asked for, unless it has a live one. One commit. The dispatcher runs it.

    Args:
        by: Who asks, what the run is recorded as.

    Raises:
        Missing: No ``/.init``: :func:`ensure` first.
    """
    plane = plane_named(NAME)
    idle = ops.run.any_live(plane).not_()
    return atomic(nu.IfDo(idle, ops.run.add(Cell.from_id(plane), by=by)))
