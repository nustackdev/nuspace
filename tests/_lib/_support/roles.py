"""Role planes made by hand, as an installed package's install trees make them: nuspace ships no planes.

nuverse's home, search and settings specs install the real ones at a
space's init. The web tests need only what the device reads: a system plane
per role, with a view, and the role naming it.
"""

from __future__ import annotations

from nuverse.plane import Kept, state_of

import nu
import nuspace
from _support import fixed
from nuspace.shapes import ROOT
from nuspace.web import ops as web
from nuspace.web.shapes import Web


__all__ = ["ROLE_PLANES", "install_roles"]

#: Each role's plane: ``role: (id, name)``.
ROLE_PLANES = {
    "home": ("p_home", "Home"),
    "search": ("p_search", "Search"),
    "settings": ("p_settings", "Settings"),
}

PROG = "def out():\n    return nu.Noop()\n"


def install_roles() -> nu.Nu:
    """A system plane per role under root, its view and the role, where the role is not set. Safe to run again."""
    steps: list[nu.Nu] = []
    for role, (pid, name) in ROLE_PLANES.items():
        unset = Web.roles[role].fallback("") == ""
        made = nuspace.atomic(
            fixed.plane(ROOT, PROG, id=pid, name=name, system=True, origin="system")
        )
        shown = nuspace.atomic(state_of(Kept, pid).editable.set(True)) >> nuspace.atomic(
            web.set_role(role, pid)
        )
        steps.append(nu.IfDo(nuspace.atomic(unset), made >> shown))
    return nu.Sequential(*steps)
