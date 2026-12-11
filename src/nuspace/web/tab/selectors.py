"""The web device's own selector, ``.web``: a cell drawing on the tab its run was asked from.

Declared as data, importable without starting the device: the kernel and
every carrier import this module, never the web server. An assembly hands
:func:`selectors` the two things only it knows, where web's tab sessions
answer and where uploads land, and puts the result first in the kernel's
selector map (``nuspace.selector.ordered``), so a web started later needs no
kernel restart.

:class:`OnTab` is the ``.web`` entry: for a cell of class ``web`` whose run
has ``env["web"] = {"sid": ..., "pane": ..., "plane": ...}`` (nav asks for it on every
web-viewer pane's run), it gives the one transform that, where the prog
loads (``nuspace.load``), makes::

    piped_session(address, sid, uploads)    the address, a term the assembly gives    the socket proxy to the tab
      the cell's ui node erased                 what its last run drew goes
      the program, its bare ui refs landed      CellRoot, under the cell's
        under the cell's node in the pane       node in the pane on the viewer

Rooted under the pane, so one plane in two panes of a tab is two runs
drawing in two places, never over each other.

No ``web`` namespace in the env (a run from ``/.init``, an agent, a test):
no transform, the cell runs headless. A plane carries the class too (it
picks the web viewer, ``nuspace.web.viewer_of``), but the entry draws cells
only: the pane's own plane, named in the env (``env["web"]["plane"]``, nav
puts it there), loads its serving prog as it is, so a web that does not
answer fails the cells that draw and never the plane's run. The address is asked at every load, so
a web restarted on another port is found by the next one; asking it raises
when no web says where it is, and that fails the cell loading.

Safe for a worker to import.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING

import nu
from nu.lang import UNSET, Unset

from ..shapes import CLASS
from ..ui.shell import Shell
from ..ui.utils import CellRoot, cell_ui
from .session import piped_session


if TYPE_CHECKING:
    from nuspace.cell import Cell
    from nuspace.selector import Entry


__all__ = ["CLASS", "NAMESPACE", "SELECTOR", "OnTab", "selectors"]


#: The selector the web device's entry is declared under: cells of class ``web``.
SELECTOR = f".{CLASS}"

#: The env namespace it reads: ``env["web"] = {"sid": ..., "pane": ...}``.
NAMESPACE = "web"


class OnTab:
    """``(cell, env) -> transforms``: the program inside tab ``env["web"]["sid"]``, its ui under the cell in pane ``env["web"]["pane"]``.

    Args:
        address: Where web serves its tab sessions, ``host:port``: a term,
            read when the cell's piped session opens. The assembly says how
            (local keeps it with its infra).
        uploads: The upload area's root, where the tab's posted files land.
            Not given, no upload view is bound.
        around: A bracket the piped session opens inside, for what reading
            ``address`` needs (a client to where it is kept). Not given, none.
    """

    __slots__ = ("address", "around", "uploads")

    def __init__(
        self, address: nu.StrArg, uploads: str | Unset = UNSET, around: nu.Nu | Unset = UNSET
    ) -> None:
        self.address = address
        self.uploads = uploads
        self.around = around

    def __call__(self, cell: Cell, env: Mapping[str, object]) -> tuple[nu.Transform, ...]:
        """The one transform drawing the running cell on the tab, or none when the run has no tab.

        The node is :func:`~nuspace.kernel.here.here_id`, read where the
        program runs, never ``cell``: that resolves only against Space.
        """
        from nuspace.kernel.here import here_id

        web = env.get(NAMESPACE)
        if not isinstance(web, Mapping) or not web.get("sid"):
            return ()
        node, pane, sid = here_id(), str(web.get("pane") or ""), str(web["sid"])
        plane = str(web.get("plane") or "")
        address, uploads, around = self.address, self.uploads, self.around

        def on_tab(term: nu.Nu) -> nu.Nu:
            rooted = CellRoot(Shell.viewer, pane, node)(term)
            erase = cell_ui(Shell.viewer, pane, node).erase()
            piped = piped_session(address, sid, erase >> rooted, uploads=uploads)
            drawn = piped if around is UNSET else nu.With(around, body=piped)
            # The pane's own plane, the run's serving prog: it draws nothing on the tab.
            return drawn if not plane else nu.If(node == plane, term, drawn)

        return (on_tab,)


def selectors(
    address: nu.StrArg, uploads: str | Unset = UNSET, around: nu.Nu | Unset = UNSET
) -> dict[str, Entry]:
    """The web device's selector map, for the kernel's: ``{".web": OnTab(address, uploads, around)}``.

    Args:
        address: Where web serves its tab sessions, a term read when a cell's session opens.
        uploads: The upload area's root. Not given, no upload view is bound.
        around: The bracket reading ``address`` needs. Not given, none.
    """
    return {SELECTOR: OnTab(address, uploads, around)}
