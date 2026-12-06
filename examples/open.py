"""A space's stores from a script, with no kernel and no web: ``local.open`` around a body of ops.

What a script or an agent uses to read and change a space, running or not.
The same space as ``space.py`` (``examples/example.nuspace``): it makes a
plane in the root, then lists the root's live children. Run it with nothing up and it
only writes the files; run it beside ``space.py`` and the kernel and web hear
the write, so the new plane shows in the browser.

Run it::

    uv run python examples/open.py

``open`` yields nothing, like every entry point: what the body wants to keep
it prints here, or writes into a ref the caller holds.
"""

from __future__ import annotations

from pathlib import Path

import nu
import nuspace
from nuspace.shapes import Space
from nuspace.shapes.node import ROOT
from nuspace.space import local


STORE = str(Path(__file__).parent / "example.nuspace")


#: A plane's prog over its children: it holds nothing and runs nothing.
PROG = "def out():\n    return nu.Noop()\n"


def made(plane: nu.ObjectRef) -> nu.Nu:
    """A plane made in the root in one commit, its minted id in ``plane``."""
    return nuspace.atomic(nuspace.plane.add(ROOT, PROG, id_into=plane))


#: Every live child of the root, its id and name, one per line, read from one snapshot.
listed = nuspace.atomic(
    nu.ForEachDo(
        nuspace.plane.children(ROOT),
        lambda child: nu.print(" ", child, Space.entries[ROOT].children[child].name),
    )
)


if __name__ == "__main__":
    nu.run_in_loop(local.init(STORE))
    nu.run_in_loop(
        local.open(
            STORE,
            body=nu.let(lambda x: made(x) >> nu.print("added plane: ", nu.str(x)), x="")
            >> nu.print("root children:")
            >> listed,
        )
    )
