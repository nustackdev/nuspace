"""Build, move and detach cells in an in-memory space, printing the tree after each step.

Run it::

    .venv/bin/python examples/tree.py
"""

from __future__ import annotations

import nu
import nustd.kv as kv
from nuspace.cell import add, attach, detach, edit
from nuspace.store import ROOT, Space, init_space


@nu.host
def Drawn(nodes: dict, entries: dict, detached: dict) -> str:  # noqa: N802
    """The tree under root, then every detached one, as text."""

    def draw(id: str, depth: int) -> list[str]:
        node = nodes[id]
        marks = "".join(f" .{c}" for c in node["cls"])
        attributes = f" {dict(node['attributes'])}" if node["attributes"] else ""
        line = f"{'    ' * depth}{node.get('name', '(no name)')}{marks}{attributes}"
        return [line, *(d for kid in entries[id]["children"] for d in draw(kid, depth + 1))]

    lines = draw(ROOT, 0)
    for id in detached:
        lines += ["detached:", *draw(id, 1)]
    return "\n".join(lines) + "\n"


def show(title: str) -> nu.Nu:
    """Print the whole space, read as one."""
    drawn = Drawn(Space.nodes, Space.entries, Space.indexes.detached)
    return nu.print(f"-- {title}") >> kv.atomic(nu.print(drawn))


def steps(team: nu.Ref, ideas: nu.Ref, helper: nu.Ref) -> nu.Nu:
    """The program. Each ref is set to the id of the cell it is named after."""
    return (
        edit(ROOT, name="home")
        >> add(ROOT, "team", into=team)
        >> add(team, "ideas", into=ideas)
        >> add(team, "helper", cls=["web", "service"], attributes={"icon": "bot"}, into=helper)
        >> show("the tree of the spec")
        >> attach(helper, team, first=True)
        >> show("helper first")
        >> attach(helper, ROOT, before=team)
        >> show("helper moved to the root, before team")
        >> detach(team)
        >> show("team detached, ideas with it")
        >> nu.TryCatch(
            kv.atomic(add(ROOT, "notes") >> add(ROOT, "helper")),
            catch=lambda err: nu.print("refused: ", err, "\n"),
        )
        >> show("two adds as one, the second refused: no notes")
        >> attach(team, helper)
        >> show("team attached under helper")
    )


if __name__ == "__main__":
    program = init_space() >> nu.let(steps, team="", ideas="", helper="")
    nu.run(nu.With(kv.memory_navigator(tags=(Space,)), body=program))
