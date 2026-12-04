"""The web device's own rule, ``.web``: a cell drawing on the tab its run was asked from.

Declared as data, importable without starting the device: the kernel and
every carrier import this module, never the web server. An assembly hands
:func:`rules` the two things only it knows, where web's tab sessions answer
and where uploads land, and puts the result first in the kernel's rule
list (``nuspace.kernel.rule_list``), so a web started later needs no
kernel restart.

:class:`WebRule`, for a cell of class ``web`` whose run has
``env["web"] = {"sid": ..., "pane": ...}`` (nav asks for it on every
web-viewer pane's run), where the prog loads (``nuspace.load``)::

    piped_session(address now, sid, uploads)    the socket proxy to the tab
      the cell's ui node erased                 what its last run drew goes
      the program, its bare ui refs landed      CellRoot, under the cell's
        under the cell's node in the pane       node in the pane on the viewer

Rooted under the pane, so one plane in two panes of a tab is two runs
drawing in two places, never over each other.

No ``web`` namespace in the env (a run from ``/.init``, an agent, a test):
no wrap, the cell runs headless. The address is asked at every load, so a
web restarted on another port is found by the next one; asking it raises
when no web says where it is, and that fails the cell loading.

Everything here pickles (classes, not closures) and is safe for a worker
to import.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING

from .session import piped_session
from .shell import Shell
from .utils import CellRoot, cell_ui


if TYPE_CHECKING:
    from collections.abc import Callable

    import nu
    from nuspace.kernel import Rule
    from nuspace.places import Cell


__all__ = ["CLASS", "NAMESPACE", "SELECTOR", "WebRule", "rules"]


#: The class the web device's rule wraps: a cell that draws on a tab.
#:
#: Given at creation, never derived. Specs that make web planes tag their
#: drawing cells with it (``CellSpec(classes=("web",))``); a cell added from
#: a tab (the viewer's ``cell.create``) gets it; code adding a drawing cell
#: without a spec passes ``classes=["web"]``. A cell without it runs
#: headless, from a tab too.
CLASS = "web"

#: The selector the web device's rule is declared under: cells of class ``web``.
SELECTOR = f".{CLASS}"

#: The env namespace it reads: ``env["web"] = {"sid": ..., "pane": ...}``.
NAMESPACE = "web"


class WebRule:
    """``rule(term, cell, env)``: the program inside tab ``env["web"]["sid"]``, its ui under the cell in pane ``env["web"]["pane"]``.

    Args:
        address: ``() -> "host:port"``, where web serves its tab sessions
            now, asked at every load. Raises when no web says where it is.
        uploads: The upload area's root, where the tab's posted files land.
            None binds no upload view.
    """

    __slots__ = ("address", "uploads")

    def __init__(self, address: Callable[[], str], uploads: str | None = None) -> None:
        self.address = address
        self.uploads = uploads

    def __call__(self, term: nu.Nu, cell: Cell, env: Mapping[str, object]) -> nu.Nu:
        """``term`` drawing on the tab, or ``term`` itself when the run has no tab."""
        web = env.get(NAMESPACE)
        if not isinstance(web, Mapping) or not web.get("sid"):
            return term
        node, pane = cell.id, str(web.get("pane") or "")
        rooted = CellRoot(Shell.viewer, pane, node)(term)
        erase = cell_ui(Shell.viewer, pane, node).erase()
        return piped_session(self.address(), str(web["sid"]), erase >> rooted, uploads=self.uploads)


def rules(address: Callable[[], str], uploads: str | None = None) -> dict[str, Rule]:
    """The web device's rules, for the kernel's list: ``{".web": WebRule(address, uploads)}``.

    Args:
        address: ``() -> "host:port"``, asked at every load.
        uploads: The upload area's root. None binds no upload view.
    """
    return {SELECTOR: WebRule(address, uploads)}
