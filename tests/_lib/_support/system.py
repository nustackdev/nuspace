"""System planes in tests: found by name under root, and their own programs run as their cells run them.

A system plane's id is minted, so a test asks for it by its name under
root. A program that reads its own plane (``nuspace.at("..")``) runs inside
a cell run; a test runs it with :class:`~nuspace.places.Here` bound to that
plane.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nuspace.places import inside
from nuspace.shapes import ROOT
from nuspace.system import plane_named
from nuspace.web.home import indexer
from nuspace.web.planes import install_indexer


if TYPE_CHECKING:
    import nu


async def named(store, name: str) -> str:
    """The id of root's child named ``name``, ``""`` when there is none."""
    return await store.read(plane_named(name))


async def as_indexer(store, term: nu.Nu) -> object:
    """``term`` run as the home indexer's cell runs it: its plane made where missing, Here bound."""
    await store.run(install_indexer())
    plane = await named(store, indexer.NAME)
    # A chain whose parent is the indexer's plane: ``at("..")`` is all the pass reads.
    return await store.run(inside(term, cell=(ROOT, plane, f"{plane}_main")))


async def catch_up(store, **kwargs: int) -> None:
    """One indexer pass, as its cell runs it. ``kwargs``: :func:`~nuspace.web.home.indexer.catch_up`'s."""
    await as_indexer(store, indexer.catch_up(**kwargs))
