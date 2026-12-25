"""Find cells by path and by selector, ask what one matches, and react to a change.

Run it::

    .venv/bin/python examples/find.py
"""

from __future__ import annotations

import asyncio

import nu
import nustd.kv as kv
from nuspace.cell import Cell, add, attach, edit
from nuspace.store import Space, init_space


root, team = Cell.from_path("/"), Cell.from_path("/team")
ideas, helper = team.at("ideas"), team.at("helper")


def tree() -> nu.Nu:
    """``/team`` with ``ideas`` and ``helper``, and ``/status``."""
    return (
        add(root, "team", cls=["board"])
        >> add(team, "ideas", cls=["web"])
        >> add(team, "helper", cls=["web", "service"], attributes={"icon": "bot"})
        >> add(root, "status", cls=["web"])
    )


def paths(ids: nu.Iterator) -> nu.Nu:
    """The paths of a stream of cells, as one line."""
    return nu.Str(", ").join(ids.map(lambda id: Cell.from_id(id).path()).to_list())


def finding() -> nu.Nu:
    """Paths, steps, selectors and matches. Nothing here changes the space."""
    return (
        nu.print("/team/helper has", helper.cls, helper.attributes)
        >> nu.print("../ideas from there is", helper.at("../ideas").path())
        >> nu.print("/team/nope is", team.at("nope").name.fallback("not there"))
        >> nu.print("children of root:", paths(root.children()))
        >> nu.print(".web:", paths(root.select(".web")))
        >> nu.print("> .web:", paths(root.select("> .web")))
        >> nu.print(".board > [icon=bot]:", paths(root.select(".board > [icon=bot]")))
        >> nu.print("helper matches .board > .web:", helper.matches(".board > .web"))
        >> nu.print("status matches .board > .web:", root.at("status").matches(".board > .web"))
    )


def watching() -> nu.Nu:
    """Print the children of ``/team`` whenever one of them comes, goes or moves."""
    look = nu.Reconcile(team.on_children_change(), nu.print("team has", paths(team.children())))
    pause = nu.Delay(0.05)
    changes = (
        pause
        >> nu.print("- add notes")
        >> add(team, "notes")
        >> pause
        >> nu.print("- rename ideas, which is no news for the parent")
        >> edit(ideas, name="plans")
        >> pause
        >> nu.print("- move helper to the root")
        >> attach(helper, root)
        >> pause
    )
    return look & changes


if __name__ == "__main__":
    program = init_space() >> tree() >> finding() >> nu.Delay(0.05) >> watching()
    asyncio.run(nu.arun(nu.With(kv.memory_navigator(tags=(Space,)), body=program)))
