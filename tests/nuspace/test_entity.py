"""Entity kinds: a Shape named in full, its verbs, where its items sit, the bound handle, search.

A kind is its own Shape. Its store verbs build plain nu over one path,
``State.entities_by_kind[kind].nodes[node].entries[key]``, the same a
``with_parent`` chain reaches; its item verbs are written per kind, and a
spec refuses a kind leaving one out.
"""

from __future__ import annotations

import pytest
from _support import fixed
from _support.entities import Note, Plain, Shown, write
from _support.made import MADE
from _support.specs import ENTITIES

import nu
import nuspace
import nustd.kv
import nustd.ui
from nu.lang import is_null
from nuspace import BaseEntity, Cell, Entity, EntitySpec
from nuspace.entity import HIT_WIDTH, EntityHandle, SearchField, address, entries, holders, matched
from nuspace.errors import Exists, Missing, Refused
from nuspace.shapes import ROOT, State
from nuspace.specs import entity_spec, entity_specs, kind_name


#: Run on both backends: in memory, and the space's sqlite files.
STORES = ("memory", "sqlite")

NOTE = "testing.Note"
PLAIN = "testing.Plain"
NOTE_SPEC, PLAIN_SPEC = ENTITIES


async def do(store, term):
    return await store.run(nuspace.atomic(term))


async def read(store, term):
    return await store.run(nuspace.atomic(term))


# --- A kind --------------------------------------------------------------------------------


def test_a_kind_is_a_shape_named_in_full_on_a_dunder():
    assert issubclass(Note, nu.Shape)
    assert Note.__kind__ == kind_name(Note) == NOTE
    assert set(Note._slots) == {"body", "stars", "done"}
    assert isinstance(Note.body, nustd.kv.StrRef)
    assert entity_spec(NOTE) is NOTE_SPEC
    assert entity_spec(PLAIN).kind is Plain
    assert [n for n in entity_specs() if n.startswith("testing.")] == [NOTE, PLAIN]

    class Deeper(Note, name="testing.Deeper"):
        pass

    assert Deeper.__kind__ == "testing.Deeper"
    assert set(Deeper._slots) == {"body", "stars", "done"}


def test_a_kind_with_no_name_or_a_bad_one_is_refused():
    with pytest.raises(TypeError, match="declares no name"):

        class Nameless(Entity):
            pass

    for wrong in ("Note", "testing.", ".Note", "a.b.c"):
        with pytest.raises(ValueError, match=r"<package>\.<Name>"):

            class Misnamed(Entity, name=wrong):
                pass


def test_a_slot_named_after_a_verb_is_refused_at_class_creation():
    with pytest.raises(TypeError, match="slot 'render' is the name of a verb"):

        class Explicit(Entity, name="testing.Explicit"):
            render = nustd.kv.StrRef.slot()

    with pytest.raises(TypeError, match="slot 'repr' is the name of a verb"):

        class Annotated(BaseEntity, name="testing.Annotated"):
            repr: nustd.kv.StrRef

    class Mixin(nu.Shape):
        search = nustd.kv.StrRef.slot()

    with pytest.raises(TypeError, match="slot 'search' is the name of a verb"):

        class Inherited(Entity, Mixin, name="testing.Inherited"):
            pass

    # Only the verbs the kind has: a BaseEntity searches nothing.
    class Bare(BaseEntity, Mixin, name="testing.Bare"):
        pass

    assert isinstance(Bare.search, nustd.kv.StrRef)


def test_a_spec_refuses_a_kind_leaving_a_written_verb_out():
    class Half(Entity, name="testing.Half"):
        @classmethod
        def repr(cls, item):
            return nu.Str("half")

    with pytest.raises(TypeError, match="writes no render, match, search_fields, render_form"):
        EntitySpec(Half)

    class Quiet(BaseEntity, name="testing.Quiet"):
        @classmethod
        def render(cls, item):
            return nu.Noop()

    with pytest.raises(TypeError, match="writes no repr"):
        EntitySpec(Quiet)
    with pytest.raises(TypeError, match="no BaseEntity subclass"):
        EntitySpec(nu.Shape)
    with pytest.raises(TypeError, match="declares no name"):
        EntitySpec(Entity)
    # render_hit is not written: it has a default.
    assert EntitySpec(Note).label == "Note"
    assert PLAIN_SPEC.label == "Plain note"


def test_an_unwritten_verb_raises_when_called():
    class Half(Entity, name="testing.Half"):
        pass

    with pytest.raises(NotImplementedError, match="Half writes no repr"):
        Half.repr(Half.get(Half.address("c", "k")))
    with pytest.raises(NotImplementedError, match="writes no search_fields"):
        Half.search_fields()


def test_a_base_entity_has_the_read_verbs_only():
    for verb in ("get", "keys", "items", "address", "render", "repr"):
        assert hasattr(Plain, verb)
    for verb in ("add", "update", "remove", "search", "match", "render_hit"):
        assert not hasattr(Plain, verb)


def test_a_missing_kind_name_is_a_named_error():
    with pytest.raises(Missing, match=r"no entity kind 'nobody\.Thing'"):
        entity_spec("nobody.Thing")
    with pytest.raises(Missing):
        Cell.from_id("c").entity("nobody.Thing")
    with pytest.raises(Missing):
        entries("nobody.Thing", "c")


# --- Item verbs ----------------------------------------------------------------------------


def test_search_fields_are_written_and_match_branches_on_what_was_asked():
    assert Note.search_fields() == [
        SearchField("text", "text", "Text"),
        SearchField("min_stars", "number", "Min stars"),
        SearchField("done", "switch", "Done"),
    ]
    item = Note.get(Note.address("c", "x"))
    asked = Note.match(item, text="a")
    both = Note.match(item, text="a", done=True)
    assert nu.tree.size(asked) < nu.tree.size(both)


def test_render_hit_defaults_to_repr_cut_in_a_text():
    item = Note.get(Note.address("c", "x"))

    def hit_text(term):
        return "TextRef(Anchor, 'hit')" in repr(term)

    hit = Note.render_hit(item)
    assert hit_text(hit)
    assert "Fallback(StrRef[Note]" in repr(hit)  # repr's read of the body
    assert str(HIT_WIDTH) in repr(hit)

    class Drawn(Note, name="testing.Drawn"):
        @classmethod
        def render_hit(cls, item):
            return Shown.body.set(item.body)

    assert not hit_text(Drawn.render_hit(item))


async def test_repr_reads_an_item_as_one_line(store):
    await store.run(write(Note, "c", "a", body="basil") >> write(Plain, "c", "a", body="mint"))
    assert await read(store, Note.repr(Note.get(Note.address("c", "a")))) == "basil"
    assert await read(store, Plain.repr(Plain.get(Plain.address("c", "a")))) == "plain: mint"


# --- Where items sit -----------------------------------------------------------------------


def test_items_are_typed_as_the_kind_under_state():
    for node in ("c", "p", ROOT):
        item = entries(Note, node)["x"]
        assert isinstance(item.body, nustd.kv.StrRef)
        assert isinstance(item["body"], nustd.kv.StrRef)
        assert isinstance(item.stars, nustd.kv.FloatRef)
        assert nu.shape.root_shape(item.body) is State
        got = Note.get(address(Note, node, "x"))
        assert nu.shape.root_shape(got.body) is State
    assert isinstance(entries(NOTE, "c")["x"].body, nustd.kv.StrRef)


async def test_items_sit_by_kind_then_node_then_key(store):
    await store.run(
        write(Note, "c1", "a", body="in a cell", stars=2.0)
        >> write(Note, "p1", "b", body="on a plane")
        >> write(Note, ROOT, "c", done=True)
        >> write(Plain, "c1", "a", body="plain")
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
    assert await store.read(Note.get({"kind": NOTE, "node": "c1", "key": "a"}).body) == "in a cell"


async def test_keys_and_items_read_one_node(store):
    assert await store.read(Note.keys("c1")) == []
    assert await store.read(Note.items("c1")) == []
    await store.run(
        write(Note, "c1", "a", body="one")
        >> write(Note, "c1", "b", body="two")
        >> write(Note, "c2", "a", body="elsewhere")
    )
    assert sorted(await store.read(Note.keys("c1"))) == ["a", "b"]
    assert sorted(await store.read(Note.items("c1"))) == [
        ("a", {"body": "one"}),
        ("b", {"body": "two"}),
    ]
    assert is_null(await store.read(Note.get(Note.address("p", "x")).body))


# --- Store verbs: writes -------------------------------------------------------------------


async def test_add_stores_the_item_whole_under_its_key_or_a_minted_one(store):
    await do(store, Note.add("c", {"body": "given", "stars": 3.0}, key="g"))
    assert await read(store, Note.get(Note.address("c", "g")).extract()) == {
        "body": "given",
        "stars": 3.0,
    }
    await store.run(MADE.set(""))
    added = await store.made(nuspace.atomic(Note.add("c", {"body": "minted"}, into=MADE)))
    assert added["kind"] == NOTE and added["node"] == "c" and added["key"].startswith("e_")
    assert await read(store, Note.get(added).body) == "minted"
    assert sorted(await read(store, Note.keys("c"))) == sorted(["g", added["key"]])
    with pytest.raises(Exists, match=r"testing\.Note g is taken at c"):
        await do(store, Note.add("c", {"body": "again"}, key="g"))
    assert await read(store, Note.get(Note.address("c", "g")).body) == "given"


async def test_update_replaces_the_item_and_remove_erases_it(store):
    addr = Note.address("c", "a")
    await do(store, Note.add("c", {"body": "one", "stars": 1.0}, key="a"))
    await do(store, Note.update(addr, {"body": "two"}))
    assert await read(store, Note.get(addr).extract()) == {"body": "two"}
    await do(store, Note.remove(addr))
    assert await read(store, Note.keys("c")) == []
    with pytest.raises(Missing, match=r"no testing\.Note a at c"):
        await do(store, Note.update(addr, {"body": "three"}))
    with pytest.raises(Missing):
        await do(store, Note.remove(addr))


async def test_every_write_refuses_another_kinds_address_and_unknown_slots(store):
    await store.run(write(Note, "c", "a", body="x"))
    with pytest.raises(Refused, match=r"an address of testing\.Plain given to testing\.Note"):
        await do(store, Note.update(Plain.address("c", "a"), {"body": "y"}))
    with pytest.raises(TypeError, match=r"\['title'\] are no slots"):
        Note.add("c", {"title": "x"})
    assert await read(store, Note.get(Note.address("c", "a")).body) == "x"


# --- The bound handle ----------------------------------------------------------------------


@pytest.fixture
async def space(store):
    """Plane ``/p`` with cells ``c1`` and ``c2``."""
    await do(
        store,
        fixed.plane(ROOT, "s", id="p", name="p")
        >> fixed.cell("p", "s", id="c1", name="c1")
        >> fixed.cell("p", "s", id="c2", name="c2"),
    )
    return store


async def test_the_handle_binds_the_cells_node(space):
    store = space
    notes = Cell.from_path("/p/c1").entity(Note)
    assert isinstance(notes, EntityHandle)
    assert notes.kind is Note
    assert Cell.from_id("c1").entity(NOTE).kind is Note
    await store.run(MADE.set(""))
    added = await store.made(nuspace.atomic(notes.add({"body": "minted"}, into=MADE)))
    assert (added["node"], added["key"][:2]) == ("c1", "e_")
    await do(store, notes.add({"body": "basil", "stars": 2.0}, key="a"))
    assert await read(store, notes.address("a")) == {"kind": NOTE, "node": "c1", "key": "a"}
    assert await read(store, notes.get("a").body) == "basil"
    assert sorted(await read(store, notes.keys())) == sorted(["a", added["key"]])
    await do(store, notes.update("a", {"body": "mint"}))
    assert dict(await read(store, notes.items()))["a"] == {"body": "mint"}
    await do(store, notes.remove("a"))
    assert await read(store, notes.keys()) == [added["key"]]
    # Only c1's: the same key elsewhere is another item.
    assert await read(store, Cell.from_id("c2").entity(Note).keys()) == []
    with pytest.raises(Missing):
        await do(store, Cell.from_path("/p/nobody").entity(Note).add({"body": "x"}))


# --- Search --------------------------------------------------------------------------------


async def test_search_walks_live_holders_and_yields_address_and_repr(space):
    store = space
    await store.run(
        write(Note, ROOT, "s", body="basil in the space")
        >> write(Note, "p", "t", body="basil on a plane", stars=4.0)
        >> write(Note, "c1", "a", body="basil in a cell", stars=1.0)
        >> write(Note, "c1", "b", body="mint")
        >> write(Note, "c2", "z", body="basil, removed")
        >> write(Plain, "c1", "a", body="basil, another kind")
    )
    await do(store, nuspace.cell.remove(Cell.from_id("c2")))
    found = await read(store, Note.search(text="basil"))
    assert sorted((a["node"], a["key"], said) for a, said in found) == [
        ("c1", "a", "basil in a cell"),
        ("p", "t", "basil on a plane"),
        (ROOT, "s", "basil in the space"),
    ]
    assert all(a["kind"] == NOTE for a, _ in found)
    both = await read(store, Note.search(text="basil", min_stars=2))
    assert [a["key"] for a, _ in both] == ["t"]
    assert len(await read(store, Note.search())) == 4
    with pytest.raises(TypeError):
        Note.search(colour="red")


async def test_holders_and_matched_read_one_kind(store):
    assert await store.read(holders(Note)) == []
    await store.run(write(Note, "c1", "a", body="x") >> write(Note, ROOT, "b", body="y"))
    assert await store.read(holders(Note)) == ["c1", ROOT]
    assert await store.read(holders(Plain)) == []
    assert await store.read(matched(Note, "c1", {"text": "x"}).to_list()) == ["a"]
    assert await store.read(matched(Note, "c1", {"text": "nope"}).to_list()) == []
