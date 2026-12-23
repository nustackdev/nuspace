"""An in-memory space held open for a whole test."""

from __future__ import annotations

from dataclasses import dataclass

import pytest
from virtuals import Navigator

import nu
import nustd.kv as kv
from nuspace import ROOT, Space, init_space


class Made(nu.Shape):
    """Where ``made`` lets an op put the id."""

    id = nu.StrRef.slot()


@dataclass
class OpenSpace:
    """A space to run terms against."""

    ctx: nu.Context

    async def run(self, term):
        """Evaluate ``term`` as it is."""
        return (await nu.arun(term, self.ctx))[0]

    async def made(self, op, *args, **kwargs):
        """Run an op that takes ``into=`` and return the id."""
        await self.run(op(*args, into=Made.id, **kwargs))
        return await self.run(Made.id)

    async def tree(self):
        """The names under root, nested, once everything stored is found to agree."""
        read = {}
        for at in ("nodes", "entries", "indexes"):
            read[at] = await self.run(kv.atomic(getattr(Space, at)))
        nodes, indexes = read["nodes"], read["indexes"]
        children = {id: list(entry["children"]) for id, entry in read["entries"].items()}
        placed = {kid: parent for parent, kids in children.items() for kid in kids}
        assert set(children) == set(nodes)
        assert indexes["parents"] == placed
        assert set(indexes["detached"]) == set(nodes) - set(placed) - {ROOT}
        for parent, kids in children.items():
            named = {nodes[kid]["name"]: kid for kid in kids}
            assert indexes["by_name"][parent]["ids"] == named

        def under(id):
            return {nodes[kid]["name"]: under(kid) for kid in children[id]}

        return under(ROOT)


@pytest.fixture
async def space():
    with kv.memory_storage() as storage:
        ctx = nu.Context().bind(Navigator, Navigator(storage), Space).bind(dict, {}, Made)
        space = OpenSpace(ctx)
        await space.run(init_space())
        yield space
