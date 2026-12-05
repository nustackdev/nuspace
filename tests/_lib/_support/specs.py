"""The specs the tests register, through the installed ``nuspace-testing`` package (``tests/_ext``).

Registered, each is named ``testing.<name>``: ``testing.plain``,
``testing.text``, ``testing.Note``. A space registers only what installed
packages add, so a test wanting a Plane, a Cell or a kind of its own adds it
here and opens the space with ``extensions=["testing"]``.
"""

from __future__ import annotations

import nu
import nuspace
from nuspace.ops.node import free_name
from nuspace.shapes import ROOT, Space
from nuspace.specs import CellSpec, ContentSpec, PlaneSpec
from nuspace.utils import MintId
from nuspace.web import ops as web

from .contents import NoteContent, PlainContent


#: The prog a text-like test cell runs.
TEXT_SRC = "def out():\n    return prose()\n"

#: A cell that appends a line every second while its pane follows the end:
#: the pane's scroll, driven from a cell (``nuspace.web.pane()``). Add it from
#: the ``/`` menu (``Tail``) in a space run with ``NUSPACE_TESTING=1``.
TAIL_SRC = """\
import nu
import nustd.ui
import nuspace.web as web

lines = nustd.ui.ListRef("lines")


def tick(i):
    return lines.append(nu.Str("line ") + nu.Format(i)) >> nu.Delay(1.0)


def out():
    return lines.clear() >> web.pane().follow("bottom") >> nu.ForRangeDo(1, 100_000, tick)
"""

#: A cell that keeps a dropped image in the space's blob store and shows it:
#: the upload intake, the worker's upload view, the blob store and its
#: mount, end to end. Add it from the ``/`` menu (``Snap``) in a space run
#: with ``NUSPACE_TESTING=1``.
SNAP_SRC = """\
import nu
import nustd.ui
import nuspace


class Snap(nustd.ui.Column):
    drop = nustd.ui.UploadFileRef.slot(accept="image/*", prompt="Drop an image")
    pic = nustd.ui.ImageRef.slot(fit="contain", radius="md", zoom=True)
    note = nustd.ui.TextRef.slot(value="")


def show(bid):
    return (
        Snap.pic.set_src(nuspace.blobs.url(bid))
        >> Snap.pic.set_download(nuspace.blobs.url(bid, download=True))
        >> Snap.note.set("Kept as " + nu.Str(bid))
    )


def store(f):
    put = nuspace.Blobs.put_stream(Snap.drop.open(), mime=f["mime"], name=f["name"])
    return Snap.note.set("Storing...") >> nu.let(show, bid=put)


def picked():
    return nu.IfDo(nu.IsNull(Snap.drop), nu.Noop(), nu.let(lambda f: store(nu.Dict(f)), f=Snap.drop))


def out():
    return nu.ReactEvery(Snap.drop.on_change(), lambda _: picked())
"""

#: The prog a test plane runs: nothing. The core progs are nuverse's.
PLANE_SRC = "def out():\n    return nu.Noop()\n"


def plane_install(
    prog: str = "",
    cells: tuple[tuple[str, str], ...] = (),
    *,
    shown: bool = True,
    own: str | None = None,
):
    """A test PlaneSpec's install: its plane and ``cells`` in one commit, then its view when ``shown``.

    Placed under ``id`` in ``parent`` (root when absent), named the wanted
    ``name``, else ``own`` when free, else a generated one. With no
    placement, under root: once by ``own`` when given, else every time.
    """
    source = prog or PLANE_SRC

    def install(spec, *, id=None, parent=None, name=None):
        def tree(pid, up):
            p, at = nu.Str(pid), nu.Str(up)
            # Read in the commit: "" is no name wanted.
            fallback = free_name(at) if own is None else free_name(at, own)
            called = fallback if name is None else nu.If(nu.Str(name) == "", fallback, name)
            adds = nuspace.plane.add(at, source, id=p, name=nu.Str(called))
            for n, src in cells:
                adds = adds >> nuspace.cell.add(p, src, name=n)
            steps = nuspace.atomic(adds)
            if shown:
                steps = steps >> nuspace.atomic(web.set_view(p, editable=True, width="doc"))
            return steps

        if id is None and parent is None and name is None:
            seeded = nu.let(tree, pid=MintId("p"), up=ROOT)
            if own is None:
                return seeded
            free = Space.indexes.by_name[ROOT].ids.get_item(own, "") == ""
            return nu.IfDo(nuspace.atomic(free), seeded)
        at = ROOT if parent is None else parent
        return nu.let(tree, pid=MintId("p") if id is None else id, up=at)

    return install


def cell_install(source: str, classes: tuple[str, ...] = ()):
    """A test CellSpec's install: one cell in plane ``parent`` under ``id``, named ``name`` or its short name when free."""

    def install(spec, *, id=None, parent=None, name=None):
        short = free_name(parent, spec.name.rpartition(".")[2])
        called = short if name is None else nu.If(nu.Str(name) == "", short, name)
        return nuspace.atomic(
            nuspace.cell.add(parent, source, id=id, name=nu.Str(called), classes=list(classes))
        )

    return install


PLANES = (
    PlaneSpec("plain", "Plain", install=plane_install()),
    PlaneSpec("jobs", "Jobs", icon="list", install=plane_install(cells=(("list", TEXT_SRC),))),
)

CELLS = (
    CellSpec(
        "text",
        "Text",
        tags=("default-for-prose",),
        install=cell_install(TEXT_SRC, ("prose",)),
    ),
    CellSpec("program", "Program", install=cell_install("def out():\n    return nu.Noop()\n")),
    CellSpec(
        "tail",
        "Tail",
        description="Appends a line a second, the pane following.",
        install=cell_install(TAIL_SRC),
    ),
    CellSpec(
        "snap",
        "Snap",
        description="Keeps a dropped image in the blob store.",
        install=cell_install(SNAP_SRC),
    ),
)

CONTENTS = (
    ContentSpec(NoteContent, description="A note: its body, its stars, done or not."),
    ContentSpec(PlainContent, label="Plain note"),
)
