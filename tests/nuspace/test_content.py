"""Content kinds: name, schema, form and match; where a kind's items sit; finding them.

A kind has no accessors of its own: :func:`entries` is the one spelling of
where its items sit at a node, the same path a ``with_parent`` chain under
``State.entities_by_kind`` reaches.
"""

from __future__ import annotations

import pytest
from _support.contents import Note, NoteContent, PlainContent, write
from _support.specs import CONTENTS

import nu
import nustd.kv
from nu.lang import is_null
from nuspace.shapes import ROOT, State
from nuspace.shapes.content import Content, SearchField, entries, holders, kind_name
from nuspace.specs import content_spec


#: Run on both backends: in memory, and the space's sqlite files.
STORES = ("memory", "sqlite")

NOTE = "testing.Note"
PLAIN = "testing.Plain"
NOTE_SPEC, PLAIN_SPEC = CONTENTS


# --- A kind --------------------------------------------------------------------------------


def test_a_kind_is_its_declared_name_and_its_schema_comes_off_the_generic():
    assert (NoteContent.name, kind_name(NoteContent)) == ("Note", NOTE)
    assert content_spec(NOTE) is NOTE_SPEC
    assert NoteContent.schema() is Note
    assert PlainContent.schema() is Note

    class Deeper(NoteContent, name="Deeper"):
        pass

    assert Deeper.schema() is Note


def test_a_kind_with_no_schema_or_no_name_is_refused():
    with pytest.raises(TypeError, match="names no schema"):
        Content.schema()
    with pytest.raises(TypeError, match="declares no name"):

        class Nameless(Content[Note]):
            pass

    with pytest.raises(ValueError, match="no dots"):

        class Dotted(Content[Note], name="a.b"):
            pass


def test_a_kind_has_no_scope_accessors():
    for gone in ("cell", "plane", "space", "at", "items", "new"):
        assert not hasattr(NoteContent, gone)


def test_the_form_is_generated_from_match_keywords():
    assert NoteContent.form() == (
        SearchField("text", "text", "Text"),
        SearchField("min_stars", "number", "Min stars"),
        SearchField("done", "switch", "Done"),
    )
    assert PlainContent.form() == ()


def test_defaults_match_everything_and_draw_nothing():
    item = entries(PlainContent, ROOT)["x"]
    assert nu.run(PlainContent.match(item))[0] is True
    assert isinstance(PlainContent.render(item), nu.Noop)
    assert isinstance(PlainContent.render_hit(item), nu.Noop)


def test_match_branches_on_what_was_asked_at_construction():
    item = entries(NoteContent, ROOT)["x"]
    asked = NoteContent.match(item, text="a")
    both = NoteContent.match(item, text="a", done=True)
    assert nu.tree.size(asked) < nu.tree.size(both)


# --- Where items sit ---------------------------------------------------------------------------


def test_entries_are_typed_as_the_kinds_shape_under_state():
    for node in ("c", "p", ROOT):
        item = entries(NoteContent, node)["x"]
        assert isinstance(item.body, nustd.kv.StrRef)
        assert isinstance(item["body"], nustd.kv.StrRef)
        assert isinstance(item.stars, nustd.kv.FloatRef)
        assert nu.shape.root_shape(item.body) is State
    by_name = entries("elsewhere.Note", "c", schema=Note)["x"]
    assert isinstance(by_name.body, nustd.kv.StrRef)


async def test_items_sit_by_kind_then_node_then_content_key(store):
    await store.run(
        write(NoteContent, "c1", "a", body="in a cell", stars=2.0)
        >> write(NoteContent, "p1", "b", body="on a plane")
        >> write(NoteContent, ROOT, "c", done=True)
        >> write(PlainContent, "c1", "a", body="plain")
    )
    assert await store.read(State.entities_by_kind.extract()) == {
        NOTE: {
            "nodes": {
                "c1": {"entries": {"a": {"body": "in a cell", "stars": 2.0}}},
                "p1": {"entries": {"b": {"body": "on a plane"}}},
                ROOT: {"entries": {"c": {"done": True}}},
            }
        },
        PLAIN: {"nodes": {"c1": {"entries": {"a": {"body": "plain"}}}}},
    }
    # The same item through a program's own chain, placed with with_parent.
    placed = Note.body.with_parent(State.entities_by_kind[NOTE].nodes["c1"].entries["a"])
    assert await store.read(placed) == "in a cell"


async def test_entries_list_and_remove_one_node(store):
    await store.run(
        write(NoteContent, "c1", "a", body="one")
        >> write(NoteContent, "c1", "b", body="two")
        >> write(NoteContent, "c2", "a", body="elsewhere")
    )
    held = entries(NoteContent, "c1")
    assert sorted(await store.read(nu.list(held.keys()))) == ["a", "b"]
    assert await store.read(held["b"].body) == "two"
    assert await store.read(entries(NoteContent, "p").exists()) is False
    assert is_null(await store.read(entries(NoteContent, "p")["x"].body))
    await store.run(nustd.kv.atomic(held["a"].erase()))
    assert await store.read(nu.list(held.keys())) == ["b"]


# --- Finding -----------------------------------------------------------------------------------


async def test_find_walks_holders_cells_then_planes_then_the_space(store):
    await store.run(
        write(NoteContent, ROOT, "s", body="basil in the space")
        >> write(NoteContent, "p", "t", body="basil on a plane", stars=4.0)
        >> write(NoteContent, "c", "a", body="basil in a cell", stars=1.0)
        >> write(NoteContent, "c", "b", body="mint")
        >> write(PlainContent, "c", "a", body="basil, another kind")
    )
    found = await store.read(NoteContent.find(text="basil"))
    assert [(a["kind"], a["node"], a["key"]) for a, _ in found] == [
        (NOTE, "c", "a"),
        (NOTE, "p", "t"),
        (NOTE, ROOT, "s"),
    ]
    assert found[0][1] == {"body": "basil in a cell", "stars": 1.0}
    both = await store.read(NoteContent.find(text="basil", min_stars=2))
    assert [a["key"] for a, _ in both] == ["t"]
    assert len(await store.read(NoteContent.find())) == 4
    with pytest.raises(TypeError):
        PlainContent.find(text="basil")


async def test_holders_list_only_the_nodes_holding_the_kind(store):
    assert await store.read(holders(NoteContent)) == []
    await store.run(
        write(NoteContent, "c1", "a", body="x") >> write(NoteContent, ROOT, "b", body="y")
    )
    assert await store.read(holders(NoteContent)) == ["c1", ROOT]
    assert await store.read(holders(PlainContent)) == []


# --- Search by kind ----------------------------------------------------------------------------


async def test_a_search_walks_only_the_live_holders_of_its_kind(store, monkeypatch):
    """The search cell's walk, run in its plane: one kind's live holders, never another kind's."""
    from virtuals.container import container_ops

    import nuspace
    from nuspace.places import inside
    from nuspace.web.planes import search

    scanned = []
    strict, absent = container_ops._strict_child_scan, container_ops.scan_or_absent

    def counted(original):
        def scan(*args, **kwargs):
            for row in original(*args, **kwargs):
                scanned.append(row)
                yield row

        return scan

    monkeypatch.setattr(container_ops, "_strict_child_scan", counted(strict))
    monkeypatch.setattr(container_ops, "scan_or_absent", counted(absent))

    ops = nuspace.plane.add(ROOT, "s", id="p", name="p")
    for c in ("c1", "c2", *(f"o{i}" for i in range(30))):
        ops = ops >> nuspace.cell.add("p", "s", id=c, name=c)
    await store.run(nuspace.atomic(ops))
    await store.run(
        write(NoteContent, "c1", "a", body="tomato in a cell")
        >> write(NoteContent, "c2", "a", body="tomato, removed")
        >> write(NoteContent, "p", "t", body="tomato on a plane")
        >> write(NoteContent, ROOT, "r", body="tomato in the space")
        >> write(PlainContent, "o0", "z", body="tomato, plainly")
        >> nuspace.atomic(nuspace.cell.remove("c2"))
    )

    async def searched(finder: str) -> tuple[list, int]:
        await store.run(nuspace.atomic(nuspace.plane.add(ROOT, "s", id=finder, name=finder)))
        scanned.clear()
        await store.run(inside(search.run({NOTE: {"text": "tomato"}}), cell=(ROOT, finder, "x")))
        reads = len(scanned)
        hits = nuspace.at.id(finder).state(search.Search).hits
        got = await store.read(hits.extract())
        return [(h["kind"], h["node"], h["key"]) for h in got], reads

    few, few_reads = await searched("s1")
    assert few == [(NOTE, "c1", "a"), (NOTE, "p", "t"), (NOTE, ROOT, "r")]
    # Thirty holders of another kind: the same hits, and nothing more scanned.
    for i in range(1, 30):
        await store.run(write(PlainContent, f"o{i}", "z", body="tomato, plainly"))
    many, many_reads = await searched("s2")
    assert many == few
    assert many_reads == few_reads > 0
