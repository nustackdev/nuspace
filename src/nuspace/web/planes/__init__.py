"""The planes the web device ships with: home, settings, search, the searches folder, the home indexer and the desk pruner.

It seeds the Favorites desk too, once per space (:func:`install_favorites`).

Each comes from an install tree, run at a local space's init beside the
supervisor's and the reactions' (:func:`install`), until they move to
nuverse as specs (V3). The web device itself seeds nothing.

Home, settings and search are found through roles (``Web.roles``), never
by id or name: each has a minted id, is system (remove refuses it), runs
:data:`~.progs.ASYNC` and is made with fixed cells. The sidebar draws them
in its nav section, out of the tree. The searches folder
(:data:`~.search.SEARCHES`), the home indexer and the desk pruner are
service planes under root, dot-named so the sidebar hides them, and found
by name: every search hangs under the folder, a reaction wakes the
indexer (:mod:`..home.indexer`), another the pruner (:mod:`..desks.pruner`).

Every tree makes its plane where missing and leaves one that is there
exactly as it is: after the space's init its cells are the owner's to
edit. A role plane is missing when its role is not set, or names a plane
with no node (a stale id); one that is removed is left alone for now.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nuspace
from nuspace.ops import node
from nuspace.ops.brackets import atomic
from nuspace.shapes.node import ROOT
from nuspace.shapes.space import Space
from nuspace.system import plane_named
from nuspace.utils import MintId

from .. import desks
from .. import ops as web
from ..desks import pruner
from ..desks.model import FAVORITES
from ..home import CELLS as HOME_CELLS
from ..home import ICON as HOME_ICON
from ..home import NAME as HOME_NAME
from ..home import indexer
from ..shapes import Web
from .progs import ASYNC, NOOP
from .search import CELLS as SEARCH_CELLS
from .search import ICON as SEARCH_ICON
from .search import NAME as SEARCH_NAME
from .search import SEARCHES
from .settings import CELLS as SETTINGS_CELLS
from .settings import ICON as SETTINGS_ICON
from .settings import NAME as SETTINGS_NAME


if TYPE_CHECKING:
    from collections.abc import Sequence


__all__ = [
    "PLANES",
    "SEARCHES",
    "install",
    "install_favorites",
    "install_indexer",
    "install_pruner",
    "install_roles",
    "install_searches",
    "role_plane",
]


#: The role planes: ``(role, name, icon, ((cell name, source), ...))``, in sidebar order.
PLANES = (
    ("home", HOME_NAME, HOME_ICON, HOME_CELLS),
    ("search", SEARCH_NAME, SEARCH_ICON, SEARCH_CELLS),
    ("settings", SETTINGS_NAME, SETTINGS_ICON, SETTINGS_CELLS),
)


def role_plane(role: nu.StrArg) -> nu.Str:
    """The plane id a role resolves to, ``""`` when it is not set. A read of Web."""
    return nu.Str(Web.roles[role].fallback(""))


def _cells(plane: nu.StrArg, cells: Sequence[tuple[str, str]], fabrics: list[str]) -> nu.Nu:
    """A new plane's cells, in order, their fabrics given: no build."""
    adds: nu.Nu = nu.Noop()
    for name, source in cells:
        adds = adds >> nuspace.cell.add(
            plane, source, name=name, fabrics=list(fabrics), origin="system"
        )
    return adds


def _role(role: str, name: str, icon: str, cells: tuple[tuple[str, str], ...]) -> nu.Nu:
    """One role's install tree: its plane and cells where missing, then its web row and the role.

    The plane gets a minted id, its name when free under root (else a
    generated one: the role finds it, never the name), and lands with its
    cells in one Space commit; its view and the role follow in one Web
    commit. Missing is the role not set, or set to an id with no node.
    """
    held = role_plane(role)
    there = (held != "").and_(Space.nodes.contains(held))

    def made(minted: nu.ObjectRef) -> nu.Nu:
        plane = nu.Str(minted)
        adds = nuspace.plane.add(
            ROOT,
            ASYNC,
            id=plane,
            name=node.free_name(ROOT, name),
            icon=icon,
            system=True,
            origin="system",
        )
        on_web = web.set_view(plane, editable=True) >> web.set_role(role, plane)
        return atomic(adds >> _cells(plane, cells, ["ui"])) >> atomic(on_web)

    return nu.IfDo(nu.Bool(atomic(there)).not_(), nu.let(made, minted=MintId("p")))


def _service(name: str, prog: str, cells: Sequence[tuple[str, str]]) -> nu.Nu:
    """A service plane under root, named ``name``, and its cells, when root has no child of that name.

    One Space commit. System, not on the web, cells that draw nothing.
    """

    def made(minted: nu.ObjectRef) -> nu.Nu:
        plane = nu.Str(minted)
        adds = nuspace.plane.add(ROOT, prog, id=plane, name=name, system=True, origin="system")
        return adds >> _cells(plane, cells, [])

    return atomic(nu.IfDo(plane_named(name) == "", nu.let(made, minted=MintId("p"))))


def install_roles() -> nu.Nu:
    """Home, search and settings, each where its role finds none. Two commits per plane made."""
    return nu.Sequential(*(_role(*spec) for spec in PLANES))


def install_searches() -> nu.Nu:
    """The searches folder where missing, one Space commit. Its prog runs nothing: a search runs alone."""
    return _service(SEARCHES, NOOP, ())


def install_indexer() -> nu.Nu:
    """The home indexer where missing, one Space commit, then its reaction where not kept yet.

    Needs the reactions plane for its reaction; a store without it gets none.
    """
    return _service(indexer.NAME, ASYNC, indexer.CELLS) >> indexer.ensure_reactions()


def install_pruner() -> nu.Nu:
    """The desk pruner where missing, one Space commit, then its reaction where not kept yet.

    Not on the web: it writes the Web store, it is never shown.
    """
    return _service(pruner.NAME, ASYNC, pruner.CELLS) >> pruner.ensure_reaction()


def install() -> nu.Nu:
    """Every install tree of the web device's planes, in a row, then Favorites. Safe to run again.

    Run at a space's init, after the kernel's (``/.init``) and the
    reactions' installs, and after web's own store init. A plane that is
    there is left as it is, its cells included.
    """
    return (
        install_roles()
        >> install_searches()
        >> install_indexer()
        >> install_pruner()
        >> install_favorites()
    )


# --- Favorites ------------------------------------------------------------------------------


def install_favorites() -> nu.Nu:
    """The Favorites desk, made once per space, empty, last among the desks (first on a new space). One Web commit, once.

    Made only while ``Web.desks_seeded`` is not set, and it sets it: a
    closed Favorites never comes back. Its id is minted as the browser
    mints them.
    """
    fresh = Web.desks_seeded.fallback(False).not_()
    made = desks.create_desk(FAVORITES) >> Web.desks_seeded.set(True)
    return atomic(nu.IfDo(fresh, made))
