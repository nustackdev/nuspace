"""Entities: a kind, its capabilities, where its items sit, its collections, search, clear_state."""

from __future__ import annotations

import pytest
from _support import fixed
from _support.entities import Film, Note, Plain, write
from _support.specs import ENTITIES

import nu
import nuspace
import nustd.kv
from nu.lang import is_null
from nuspace import Cell, Entity
from nuspace.entity import (
    SupportsForm,
    SupportsMatch,
    SupportsRender,
    SupportsRepr,
    SupportsSearchForm,
    SupportsStr,
    collection,
    kind_name,
    search,
)
from nuspace.entity.refs import nodes
from nuspace.shapes import ROOT, State
from nuspace.specs import EntitySpec, entity_spec, entity_specs
from nuspace.utils.reads import keys_of


#: Run on both backends: in memory, and the space's sqlite files.
STORES = ("memory", "sqlite")

NOTE = "testing.Note"
PLAIN = "testing.Plain"
NOTE_SPEC, PLAIN_SPEC = ENTITIES


class Loose(Entity, name="elsewhere.Loose"):
    """A kind no installed package registers."""

    body = nustd.kv.StrRef.slot()


async def do(store, term):
    return await store.run(nuspace.atomic(term))


@pytest.fixture
async def space(store):
    """Plane ``p`` with cells ``c1``, ``c2`` under root."""
    await do(
        store,
        fixed.plane(ROOT, "s", id="p", name="p")
        >> fixed.cell("p", "s", id="c1", name="c1")
        >> fixed.cell("p", "s", id="c2", name="c2"),
    )
    return store


# --- A kind -------------------------------------------------------------------------------


def test_a_kind_is_its_declared_name_off_the_class():
    assert kind_name(Note) == NOTE
    assert entity_spec(NOTE) is NOTE_SPEC
    assert NOTE_SPEC.name == NOTE
    # Other installed packages (nuverse) register kinds too: only the test kinds are asserted.
    assert [n for n in entity_specs() if n.startswith("testing.")] == [NOTE, PLAIN]
    assert (NOTE_SPEC.label, PLAIN_SPEC.label) == ("Note", "Plain note")


def test_the_kind_name_leaves_a_name_slot_free():
    class Doc(Entity, name="testing.Doc"):
        name = nustd.kv.StrRef.slot()

    assert kind_name(Doc) == "testing.Doc"
    assert isinstance(Doc.name, nustd.kv.StrRef)


def test_a_kind_with_no_name_or_a_short_one_is_refused():
    with pytest.raises(TypeError, match="declares no name"):

        class Nameless(Entity):
            pass

    for wrong in ("Note", "testing.", ".Note", "a.b.c"):
        with pytest.raises(ValueError, match=r"<package>\.<Name>"):

            class Misnamed(Entity, name=wrong):
                pass


def test_the_base_has_no_verbs():
    for verb in ("match", "render", "form", "search_form", "repr", "str", "find", "entries", "add"):
        assert not hasattr(Entity, verb)


def test_an_entity_spec_refuses_a_non_entity():
    for wrong in (Film, object, "testing.Note", Note.body):
        with pytest.raises(TypeError, match="no Entity subclass"):
            EntitySpec(wrong)


def test_a_spec_requires_no_verbs():
    assert EntitySpec(Plain).kind is Plain


# --- Capabilities -------------------------------------------------------------------------


def test_capabilities_are_checked_on_the_class():
    for proto in (
        SupportsMatch,
        SupportsRender,
        SupportsForm,
        SupportsSearchForm,
        SupportsRepr,
        SupportsStr,
    ):
        assert isinstance(Note, proto)
        assert not isinstance(Plain, proto)
        assert not isinstance(Loose, proto)


async def test_verbs_work_on_an_embedded_entity(store):
    # A Note held inside a node's own State: a plain Shape, not in any collection.
    review = State.nodes["c"].to(nustd.kv.ShapeRef.slot(Film)).review
    assert isinstance(review.body, nustd.kv.StrRef)
    await store.run(nustd.kv.atomic(review.body.set("Basil, the film") >> review.stars.set(4.0)))
    assert await store.read(Note.match(review, text="basil", min_stars=3)) is True
    assert await store.read(Note.match(review, done=True)) is False
    # Its repr is plain data, never ui; its str one line of text.
    assert await store.read(Note.repr(review)) == {
        "body": "Basil, the film",
        "stars": 4.0,
        "done": False,
    }
    assert await store.read(Note.str(review)) == "Basil, the film"


# --- Where items sit ----------------------------------------------------------------------


async def test_items_sit_by_kind_then_node_then_key(store):
    await store.run(
        write(Note, "c1", "a", body="in a cell", stars=2.0)
        >> write(Note, "p1", "b", body="on a plane")
        >> write(Note, ROOT, "c", done=True)
        >> write(Plain, "c1", "a", body="plain")
    )
    # Every level lists its own ids only, in the order they were first written.
    assert await store.read(keys_of(State.entities)) == [NOTE, PLAIN]
    assert await store.read(keys_of(nodes(NOTE))) == ["c1", "p1", ROOT]
    assert await store.read(keys_of(nodes(PLAIN))) == ["c1"]
    assert await store.read(keys_of(collection(Note, "c1"))) == ["a"]
    assert await store.read(collection(Note, "c1")["a"].body) == "in a cell"
    assert await store.read(collection(Note, ROOT)["c"].done) is True


async def test_levels_are_made_on_the_first_write(store):
    assert await store.read(nodes(NOTE).exists()) is False
    assert await store.read(collection(Note, "c1").exists()) is False
    assert await store.read(keys_of(collection(Note, "c1"))) == []
    assert is_null(await store.read(collection(Note, "c1")["x"].body))
    await store.run(write(Note, "c1", "x", body="first"))
    assert await store.read(nodes(NOTE).exists()) is True
    assert await store.read(collection(Note, "c1").exists()) is True
    assert await store.read(collection(Note, "c2").exists()) is False


async def test_a_collection_keeps_its_items_in_order_and_removes_one(store):
    held = collection(Note, "c1")
    await store.run(
        write(Note, "c1", "b", body="two")
        >> write(Note, "c1", "a", body="one")
        >> write(Note, "c2", "a", body="elsewhere")
    )
    assert await store.read(keys_of(held)) == ["b", "a"]
    assert await store.read(held.contains("a")) is True
    await store.run(nustd.kv.atomic(held.del_item("b")))
    assert await store.read(keys_of(held)) == ["a"]
    await store.run(nustd.kv.atomic(held["a"].erase()))
    assert await store.read(keys_of(held)) == []
    assert await store.read(keys_of(collection(Note, "c2"))) == ["a"]


def test_a_collection_is_an_ordered_dict_typed_as_the_kind_by_class_or_name():
    for kind in (Note, NOTE):
        held = collection(kind, "c")
        assert isinstance(held, nustd.kv.OrderedDictRef)
        assert isinstance(held["x"].body, nustd.kv.StrRef)
        assert isinstance(held["x"].stars, nustd.kv.FloatRef)
        assert nu.shape.root_shape(held["x"].body) is State
    with pytest.raises(LookupError, match=r"elsewhere\.Loose"):
        collection("elsewhere.Loose", "c")
    with pytest.raises(TypeError, match="no Entity subclass"):
        collection(Film, "c")
    # An unregistered kind is still reached by its class.
    assert isinstance(collection(Loose, "c")["x"].body, nustd.kv.StrRef)


# --- Through a cell -----------------------------------------------------------------------


class Counter(nu.Shape):
    value = nustd.kv.IntRef.slot()


async def test_a_cells_state_is_a_typed_shape_ref(space):
    store = space
    held = Cell.from_id("c1").state(Counter)
    assert isinstance(held, nustd.kv.ShapeRef)
    assert isinstance(held.value, nustd.kv.IntRef)
    assert await store.read(held.exists()) is False
    await do(store, held.value.set(3))
    assert await store.read(held.value) == 3
    assert await store.read(held.extract()) == {"value": 3}
    assert (
        await store.read(State.nodes[nu.Str("c1")].to(nustd.kv.ShapeRef.slot(Counter)).value) == 3
    )
    # Flat: the Shape's slots sit right under the node.
    assert await store.read(keys_of(State.nodes)) == ["c1"]
    await do(store, held.erase())
    assert await store.read(held.exists()) is False


async def test_a_cells_collection_and_entity_by_class_and_by_name(space):
    store = space
    c1 = Cell.from_path("/p/c1")
    await do(
        store,
        c1.entity(Note, "a").body.set("by class")
        >> c1.entity(NOTE, "b").body.set("by name")
        >> c1.collection(Note)["c"].stars.set(1.0),
    )
    assert await store.read(keys_of(c1.collection(NOTE))) == ["a", "b", "c"]
    assert await store.read(c1.collection(Note)["b"].body) == "by name"
    assert await store.read(c1.entity(NOTE, "a").body) == "by class"
    assert await store.read(keys_of(nodes(NOTE))) == ["c1"]


# --- Search -------------------------------------------------------------------------------


def hits(found):
    return [(h["kind"], h["node"], h["key"]) for h in found["hits"]]


async def test_search_finds_what_match_holds_for_node_by_node(space):
    store = space
    await store.run(
        write(Note, "c1", "a", body="basil in a cell", stars=1.0)
        >> write(Note, "c1", "b", body="mint")
        >> write(Note, "p", "t", body="basil on a plane", stars=4.0)
        >> write(Note, ROOT, "s", body="basil in the space")
        >> write(Plain, "c1", "a", body="basil, another kind")
        >> write(Loose, "c1", "a", body="basil, unregistered")
    )
    found = await store.read(search(Note, text="basil"))
    assert hits(found) == [(NOTE, "c1", "a"), (NOTE, "p", "t"), (NOTE, ROOT, "s")]
    assert hits(await store.read(search(NOTE, text="basil", min_stars=2))) == [(NOTE, "p", "t")]
    assert len((await store.read(search(Note)))["hits"]) == 4
    # Other kinds' items are left as they were.
    assert await store.read(collection(Plain, "c1")["a"].body) == "basil, another kind"
    assert await store.read(collection(Loose, "c1")["a"].body) == "basil, unregistered"


async def test_search_skips_removed_nodes_and_finds_nothing_in_an_empty_kind(space):
    store = space
    assert await store.read(search(Note)) == {"hits": [], "after": ""}
    await store.run(write(Note, "c1", "a", body="x") >> write(Note, "c2", "a", body="y"))
    await do(store, nuspace.cell.remove(Cell.from_id("c2")))
    assert hits(await store.read(search(Note))) == [(NOTE, "c1", "a")]
    # The removed node keeps its items.
    assert await store.read(collection(Note, "c2")["a"].body) == "y"


async def test_search_reads_a_page_of_nodes_and_goes_on_past_its_cursor(space):
    store = space
    await store.run(
        write(Note, "c1", "a", body="basil")
        >> write(Note, "p", "t", body="mint")
        >> write(Note, ROOT, "s", body="basil")
    )
    first = await store.read(search(Note, text="basil", limit=2))
    assert (hits(first), first["after"]) == ([(NOTE, "c1", "a")], "p")
    rest = await store.read(search(Note, text="basil", after=first["after"], limit=2))
    assert (hits(rest), rest["after"]) == ([(NOTE, ROOT, "s")], "")


async def test_search_raises_on_a_cursor_whose_items_were_erased(space):
    store = space
    await store.run(write(Note, "c1", "a", body="basil") >> write(Note, "p", "t", body="mint"))
    first = await store.read(search(Note, limit=1))
    assert first["after"] == "c1"
    await do(store, nuspace.cell.clear_state("c1"))
    with pytest.raises(nuspace.errors.Missing, match="search cursor c1"):
        await store.read(search(Note, after=first["after"], limit=1))


def test_search_refuses_a_kind_with_no_match():
    with pytest.raises(TypeError, match="no match"):
        search(Plain)
    with pytest.raises(LookupError):
        search("elsewhere.Loose")


# --- clear_state --------------------------------------------------------------------------


async def test_clear_state_erases_the_node_under_every_kind_present(space):
    store = space
    await store.run(
        write(Note, "c1", "a", body="x")
        >> write(Plain, "c1", "a", body="x")
        >> write(Loose, "c1", "a", body="unregistered")
        >> write(Note, "c2", "a", body="kept")
        >> write(Loose, "c2", "a", body="kept")
    )
    await do(store, Cell.from_id("c1").state(Counter).value.set(1))
    await do(store, nuspace.cell.clear_state("c1"))
    for kind in (Note, Plain, Loose):
        assert await store.read(keys_of(collection(kind, "c1"))) == []
    assert await store.read(Cell.from_id("c1").state(Counter).exists()) is False
    assert await store.read(collection(Note, "c2")["a"].body) == "kept"
    assert await store.read(collection(Loose, "c2")["a"].body) == "kept"
