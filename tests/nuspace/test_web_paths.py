"""``/c/`` URLs: permalinks out (``web.href``), paths for the address bar (``web.path``), and back (``web.resolve``)."""

from __future__ import annotations

from _support import fixed

import nuspace
import nuspace.web as web
from nuspace.shapes import ROOT
from nuspace.web.interactions import path_url, url


PROG = "def out():\n    return None\n"


async def do(store, term):
    return await store.run(nuspace.atomic(term))


async def _tree(store):
    await do(store, fixed.plane(ROOT, PROG, id="p1", name="team"))
    await do(store, fixed.plane("p1", PROG, id="p2", name="growth-notes"))
    await do(store, fixed.cell("p2", PROG, id="c1", name="teaser", fabrics=[]))


def test_urls_are_permalinks_and_paths():
    assert url("p_1", {"id": 3}) == "/c/@p_1?id=3"
    assert url("p_1") == "/c/@p_1"
    assert path_url("/team/growth notes") == "/c/team/growth%20notes"
    assert path_url("/") == "/c/"


async def test_a_path_resolves_by_names_and_by_id(store):
    await _tree(store)
    resolve = lambda u: store.read(web.resolve(u))  # noqa: E731
    assert await resolve("/c/team/growth-notes/teaser") == "c1"
    assert await resolve("/c/team?x=1") == "p1"
    assert await resolve("/c/@p1/growth-notes") == "p2"
    assert await resolve("/c/@p2") == "p2"
    assert await resolve("/c/") == ROOT
    assert await resolve("/c/team/nope") == ""
    assert await resolve("/c/@gone") == ""


async def test_a_rename_moves_the_path_and_keeps_the_permalink(store):
    await _tree(store)
    assert await store.read(web.path("p2")) == "/team/growth-notes"
    await do(store, nuspace.cell.rename(nuspace.Cell.from_id("p2"), "growth"))
    assert await store.read(web.path("p2")) == "/team/growth"
    assert await store.read(web.resolve("/c/team/growth")) == "p2"
    assert await store.read(web.resolve("/c/team/growth-notes")) == ""
    assert await store.read(web.href("p2")) == "/c/@p2"


async def test_a_removed_cell_resolves_to_nothing(store):
    await _tree(store)
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("p2")))
    assert await store.read(web.resolve("/c/team/growth-notes")) == ""
    assert await store.read(web.resolve("/c/@c1")) == ""
