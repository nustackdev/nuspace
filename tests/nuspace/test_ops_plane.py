"""``nuspace.plane`` and the generic ops on planes: each op's writes, its raises, the reads.

A plane is a node with a container's entry list; the ops that work on any
node (move, transfer, rename, remove, restore, ...) are ``nuspace.cell``'s
and are exercised here on planes. Every op is a bare term, run here inside
``nuspace.atomic`` as a caller would.
"""

from __future__ import annotations

import re

import pytest
from _support import fixed
from _support.made import MADE

import nu
import nuspace
from nu.lang import UNSET, is_null
from nuspace.errors import Exists, Missing, Refused, Removed
from nuspace.shapes import ROOT, Space
from nuspace.utils.tree import chain_of, path_of


#: Run on both backends: in memory, and the space's sqlite files.
STORES = ("memory", "sqlite")

nodes = Space.nodes
names = Space.indexes.by_name

#: A prog no build runs: not python, so it uses no fabric.
SRC = "s"

#: A minted id: ``adjective-noun-xxxxxx``, the tail base57.
SLUG = r"[a-z]+-[a-z]+-[1-9A-HJ-NP-Za-km-z]{6}"


def plane(id=UNSET, parent=ROOT, **kw):
    """``nuspace.plane.add`` with a prog, named after its id unless told otherwise."""
    if id is not UNSET:
        kw.setdefault("name", id)
    return fixed.plane(parent, SRC, id=id, **kw)


async def do(store, term):
    return await store.run(nuspace.atomic(term))


async def children(store, p=ROOT):
    return await store.read(nuspace.plane.children(p))


async def test_add_writes_the_node_its_entry_and_its_indexes(store):
    p = await store.made(
        nuspace.atomic(
            nuspace.plane.add(
                ROOT,
                "def out():\n    return nu.Noop()\n",
                name="Notes",
                icon="lucide:book",
                classes=["board"],
                meta={"tone": "calm"},
                id_into=MADE,
            )
        )
    )
    assert re.fullmatch(SLUG, p), p
    row = await store.read(nodes[p].extract())
    assert {
        k: row[k] for k in ("kind", "icon", "classes", "version", "prog_version", "spec", "fabrics")
    } == {
        "kind": "plane",
        "icon": "lucide:book",
        "classes": ["board"],
        "version": 0,
        "prog_version": 1,
        "spec": "",
        "fabrics": [],
    }
    assert row["system"] is False
    assert row["meta"] == {"tone": "calm"}
    assert row["created_at"] == row["modified_at"]
    assert await children(store) == [p]
    assert await store.read(Space.entries[ROOT].children[p].extract()) == {"name": "Notes"}
    assert await store.read(names[ROOT].ids["Notes"]) == p
    assert await store.read(nu.list(Space.indexes.by_node[p].ids.keys())) == [ROOT]
    # Its own entry list and name index, empty, ready for children.
    assert await store.read(nuspace.plane.children(p)) == []
    assert await store.read(names[p].ids.extract()) == {}


async def test_add_places_before_or_after_a_sibling_else_at_the_end(store):
    await do(store, plane("a") >> plane("c"))
    await do(store, plane("b", before="c"))
    await do(store, plane("d", after="a"))
    assert await children(store) == ["a", "d", "b", "c"]


async def test_add_is_create_only(store):
    await do(store, plane("a", name="k"))
    with pytest.raises(Exists, match="plane a exists"):
        await do(store, plane("a", name="other"))
    with pytest.raises(Exists, match="name k is taken in plane root"):
        await do(store, plane("b", name="k"))
    assert await children(store) == ["a"]


async def test_add_raises_on_a_parent_or_anchor_that_is_not_there(store):
    await do(store, plane("a") >> plane("x", parent="a"))
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("a")))
    with pytest.raises(Missing, match="no plane nope"):
        await do(store, plane("b", parent="nope"))
    with pytest.raises(Removed, match="plane a is removed"):
        await do(store, plane("b", parent="a"))
    # Below a removed plane: removed too, its own entry unstamped.
    with pytest.raises(Removed, match="plane x is removed"):
        await do(store, plane("b", parent="x"))
    with pytest.raises(Missing):
        await do(store, plane("b", before="nope"))
    await do(store, plane("c") >> plane("y", parent="c"))
    with pytest.raises(Refused, match="plane y is not on plane root"):
        await do(store, plane("b", after="y"))
    # A cell holds nothing.
    await do(store, fixed.cell("c", SRC, id="leaf", name="leaf"))
    with pytest.raises(Refused, match="cell leaf is not a plane"):
        await do(store, plane("b", parent="leaf"))


async def test_add_refuses_bad_literals_when_it_runs(store):
    with pytest.raises(Refused, match="root's"):
        await do(store, plane(ROOT))
    for bad in ("a b", "a/b", "@a", ".."):
        with pytest.raises(Refused, match="names"):
            await do(store, plane(name=bad))
    with pytest.raises(Refused, match="icon"):
        await do(store, plane(icon="book"))
    with pytest.raises(TypeError, match="not both"):
        plane(before="a", after="b")
    with pytest.raises(TypeError, match="prog"):
        nuspace.plane.add(ROOT)


async def test_add_refuses_a_name_term_spelled_wrong(store):
    with pytest.raises(Refused, match="names"):
        await do(store, plane("a", name=nu.Str("a/b")))
    with pytest.raises(Refused, match="names"):
        await do(store, plane("a", name=nu.Str("My notes")))
    await do(store, plane("b", name=nu.Str("My-notes_2.v")))
    assert await store.read(names[ROOT].ids["My-notes_2.v"]) == "b"
    # "" is no name: the id.
    await do(store, plane("d", name=nu.Str("")))
    assert await store.read(names[ROOT].ids["d"]) == "d"
    # A leading dot is an ordinary name.
    await do(store, plane("c", name=".hidden"))
    assert await store.read(names[ROOT].ids[".hidden"]) == "c"


async def test_add_mints_a_slug_and_appends_it_to_the_creation_order(store):
    made = []
    for _ in range(3):
        made.append(await store.made(nuspace.atomic(nuspace.plane.add(ROOT, SRC, id_into=MADE))))
    assert all(re.fullmatch(SLUG, p) for p in made), made
    planes = Space.indexes.planes
    assert await store.read(nu.list(planes.keys())) == made
    assert await store.read(nu.list(planes.reversed_keys(limit=2))) == made[::-1][:2]
    # Root is in neither index; a cell goes in the other.
    c = await store.made(nuspace.atomic(nuspace.cell.add(made[0], SRC, id_into=MADE)))
    assert await store.read(nu.list(Space.indexes.cells.keys())) == [c]


async def test_names_keep_case_and_are_unique_per_plane_only(store):
    # Notes and notes are two names; one name repeats in two planes.
    await do(store, plane("a", name="Notes") >> plane("b", name="notes"))
    assert await store.read(names[ROOT].ids.extract()) == {"Notes": "a", "notes": "b"}
    with pytest.raises(Exists, match="Notes"):
        await do(store, plane("c", name="Notes"))
    await do(store, plane("c", parent="a", name="Notes"))
    assert await store.read(names["a"].ids.extract()) == {"Notes": "c"}


async def test_add_with_no_name_is_named_by_its_id(store):
    made = [await store.made(nuspace.atomic(nuspace.plane.add(ROOT, SRC, id_into=MADE)))]
    made.append(await store.made(nuspace.atomic(nuspace.plane.add(ROOT, SRC, id_into=MADE))))
    called = [await store.read(Space.entries[ROOT].children[p].name) for p in made]
    assert called == made
    assert await store.read(names[ROOT].ids.extract()) == {p: p for p in made}


async def test_add_hands_back_its_name(store):
    term = nuspace.plane.add(ROOT, SRC, name="notes", name_into=MADE)
    assert await store.made(nuspace.atomic(term)) == "notes"


async def test_add_mints_at_evaluation(store):
    term = nuspace.atomic(nuspace.plane.add(ROOT, SRC, id_into=MADE))
    first, second = await store.made(term), await store.made(term)
    assert first != second
    assert await children(store) == [first, second]


async def test_children_can_leave_out_planes_and_child_planes_keeps_only_them(store):
    await do(
        store,
        fixed.cell(ROOT, SRC, id="c1", name="c1")
        >> plane("p1")
        >> fixed.cell(ROOT, SRC, id="c2", name="c2")
        >> plane("p2")
        >> fixed.cell(ROOT, SRC, id="gone", name="gone")
        >> plane("q")
        >> fixed.cell("p1", SRC, id="inner", name="inner"),
    )
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("gone")))
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("q")))
    assert await children(store) == ["c1", "p1", "c2", "p2"]
    assert await store.read(nuspace.plane.children(ROOT, exclude_planes=True)) == ["c1", "c2"]
    held = nuspace.plane.children(ROOT, exclude_planes=nu.Bool(True))
    assert await store.read(held) == ["c1", "c2"]
    assert await store.read(nuspace.plane.child_planes(ROOT)) == ["p1", "p2"]
    # One level only: a child plane's own cells are not the parent's.
    assert await store.read(nuspace.plane.children("p1", exclude_planes=True)) == ["inner"]
    assert await store.read(nuspace.plane.child_planes("p2")) == []
    assert await store.read(nuspace.plane.children("p2", exclude_planes=True)) == []


async def test_remove_stamps_the_entry_and_takes_the_subtree_along(store):
    await do(
        store,
        plane("a")
        >> plane("b", parent="a")
        >> plane("c", parent="b")
        >> fixed.cell("a", SRC, id="ca", name="ca")
        >> fixed.cell("c", SRC, id="cc", name="cc"),
    )
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("cc")))
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("a")))
    assert await children(store) == []
    # Only the entry it went through is stamped; nothing below is written.
    assert await store.read(Space.entries[ROOT].children["a"].removed_at.exists()) is True
    assert await store.read(Space.entries["a"].children["b"].removed_at.exists()) is False
    # Removed before by itself: its own stamp stays.
    assert await store.read(Space.entries["c"].children["cc"].removed_at.exists()) is True
    # The names are freed in their plane; nodes and the entries below are kept.
    assert await store.read(names[ROOT].ids.extract()) == {}
    assert await store.read(names["a"].ids.extract()) == {"b": "b", "ca": "ca"}
    assert await store.read(nu.list(Space.entries["a"].children.keys())) == ["b", "ca"]
    assert await store.read(nu.list(Space.removed.keys())) == ["c/cc", "root/a"]
    assert await store.read(Space.removed["root/a"].extract()) == {"container": ROOT, "node": "a"}
    for gone in ("a", "b", "c", "ca", "cc"):
        assert await store.read(nuspace.cell.exists(nuspace.Cell.from_id(gone))) is False, gone
        assert (
            await store.read(nuspace.cell.exists(nuspace.Cell.from_id(gone), removed=True)) is True
        ), gone
    # The name is free again.
    await do(store, plane("d", name="a"))


async def test_remove_raises_on_missing_removed_root_and_system(store):
    await do(store, plane("a") >> plane("s", system=True) >> plane("k", parent="a"))
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("a")))
    with pytest.raises(Missing):
        await do(store, nuspace.cell.remove(nuspace.Cell.from_id("nope")))
    with pytest.raises(Removed):
        await do(store, nuspace.cell.remove(nuspace.Cell.from_id("a")))
    with pytest.raises(Removed):
        await do(store, nuspace.cell.remove(nuspace.Cell.from_id("k")))
    with pytest.raises(Refused, match="plane s is a system plane"):
        await do(store, nuspace.cell.remove(nuspace.Cell.from_id("s")))
    with pytest.raises(Refused, match="root"):
        await do(store, nuspace.cell.remove(nuspace.Cell.from_id(ROOT)))
    with pytest.raises(Refused, match="root"):
        await do(store, nuspace.cell.remove(nuspace.Cell.from_id(nu.Str(ROOT))))


async def unstamped(store, *ids):
    """Zero each node's ``modified_at`` and a plane's ``Children.modified_at``, so a test sees which ones an op stamps."""
    zero = [nodes[p].modified_at.set(0.0) for p in ids]
    zero += [nu.IfDo(Space.entries.contains(p), Space.entries[p].modified_at.set(0.0)) for p in ids]
    await do(store, nu.Sequential(*zero))


async def stamped(store, *ids):
    """Whether each node's own ``modified_at`` moved since :func:`unstamped`."""
    return [await store.read(nodes[p].modified_at) > 0 for p in ids]


async def relisted(store, *ids):
    """Whether each plane's ``Children.modified_at`` moved since :func:`unstamped`."""
    return [await store.read(Space.entries[p].modified_at) > 0 for p in ids]


async def test_move_reorders_among_siblings_and_to_the_end(store):
    await do(store, plane("a") >> plane("b") >> plane("c"))
    await do(store, nuspace.cell.move(nuspace.Cell.from_id("c"), before="a"))
    assert await children(store) == ["c", "a", "b"]
    await do(store, nuspace.cell.move(nuspace.Cell.from_id("c")))
    assert await children(store) == ["a", "b", "c"]
    await do(store, nuspace.cell.move(nuspace.Cell.from_id("c")))
    assert await children(store) == ["a", "b", "c"]
    await do(store, nuspace.cell.move(nuspace.Cell.from_id("a"), after="b"))
    assert await children(store) == ["b", "a", "c"]
    assert await store.read(nu.list(Space.indexes.by_node["a"].ids.keys())) == [ROOT]


async def test_move_stamps_the_parents_children_and_no_node(store):
    await do(store, plane("a") >> plane("x", parent="a") >> plane("y", parent="a"))
    await unstamped(store, ROOT, "a", "x", "y")
    await do(store, nuspace.cell.move(nuspace.Cell.from_id("y"), before="x"))
    assert await children(store, "a") == ["y", "x"]
    assert await stamped(store, ROOT, "a", "x", "y") == [False] * 4
    assert await relisted(store, ROOT, "a", "x", "y") == [False, True, False, False]


async def test_move_is_allowed_for_a_system_plane(store):
    await do(store, plane("a") >> plane("s", system=True))
    await do(store, nuspace.cell.move(nuspace.Cell.from_id("s"), before="a"))
    assert await children(store) == ["s", "a"]


async def test_move_refuses_root_and_a_bad_anchor(store):
    await do(
        store,
        plane("a")
        >> plane("b", parent="a")
        >> plane("d")
        >> plane("e")
        >> nuspace.cell.remove(nuspace.Cell.from_id("e")),
    )
    with pytest.raises(Refused, match="root"):
        await do(store, nuspace.cell.move(nuspace.Cell.from_id(ROOT)))
    with pytest.raises(Refused, match="root"):
        await do(store, nuspace.cell.move(nuspace.Cell.from_id(nu.Str(ROOT))))
    with pytest.raises(Refused, match="not on"):
        await do(store, nuspace.cell.move(nuspace.Cell.from_id("d"), before="b"))
    with pytest.raises(Refused, match="itself"):
        await do(store, nuspace.cell.move(nuspace.Cell.from_id("d"), before=nu.Str("d")))
    with pytest.raises(Missing):
        await do(store, nuspace.cell.move(nuspace.Cell.from_id("nope")))
    with pytest.raises(Missing):
        await do(store, nuspace.cell.move(nuspace.Cell.from_id("d"), before="nope"))
    with pytest.raises(Removed):
        await do(store, nuspace.cell.move(nuspace.Cell.from_id("e")))
    with pytest.raises(Removed):
        await do(store, nuspace.cell.move(nuspace.Cell.from_id("d"), before="e"))
    with pytest.raises(TypeError):
        nuspace.cell.move(nuspace.Cell.from_id("d"), before="a", after="a")
    assert await children(store) == ["a", "d"]


async def test_transfer_reparents_with_both_sides_in_one_commit(store):
    await do(
        store,
        plane("a")
        >> plane("b")
        >> plane("x", parent="b")
        >> plane("y", parent="b")
        >> plane("k", parent="a")
        >> fixed.cell("a", SRC, id="c", name="c"),
    )
    await do(store, nuspace.cell.transfer(nuspace.Cell.from_id("a"), "b", before="y"))
    assert await children(store) == ["b"]
    assert await children(store, "b") == ["x", "a", "y"]
    assert await store.read(nu.list(Space.indexes.by_node["a"].ids.keys())) == ["b"]
    assert await store.read(names[ROOT].ids.extract()) == {"b": "b"}
    assert await store.read(names["b"].ids["a"]) == "a"
    assert await children(store, "a") == ["k", "c"]
    assert await store.read(path_of(chain_of("k"))) == "/b/a/k"
    await do(store, nuspace.cell.transfer(nuspace.Cell.from_id("k"), ROOT, name="kay"))
    assert await children(store) == ["b", "k"]
    assert await children(store, "a") == ["c"]
    assert await store.read(path_of(chain_of("k"))) == "/kay"


async def test_transfer_stamps_both_parents_children_and_no_node(store):
    await do(store, plane("a") >> plane("b") >> plane("c") >> plane("x", parent="a"))
    await unstamped(store, ROOT, "a", "b", "c", "x")
    await do(store, nuspace.cell.transfer(nuspace.Cell.from_id("x"), "b"))
    assert await stamped(store, ROOT, "a", "b", "c", "x") == [False] * 5
    assert await relisted(store, ROOT, "a", "b", "c", "x") == [False, True, True, False, False]


async def test_transfer_refuses(store):
    await do(
        store,
        plane("a")
        >> plane("b", parent="a")
        >> plane("c", parent="b")
        >> plane("d")
        >> plane("s", system=True)
        >> plane("t", parent="d", system=True)
        >> plane("e")
        >> plane("n", parent="a", name="d")
        >> nuspace.cell.remove(nuspace.Cell.from_id("e")),
    )
    with pytest.raises(Refused, match="root"):
        await do(store, nuspace.cell.transfer(nuspace.Cell.from_id(ROOT), "a"))
    with pytest.raises(Refused, match="root"):
        await do(store, nuspace.cell.transfer(nuspace.Cell.from_id(nu.Str(ROOT)), "a"))
    with pytest.raises(Refused, match="plane d is on plane root already"):
        await do(store, nuspace.cell.transfer(nuspace.Cell.from_id("d"), ROOT))
    with pytest.raises(Refused, match="plane s is a system plane"):
        await do(store, nuspace.cell.transfer(nuspace.Cell.from_id("s"), "a"))
    with pytest.raises(Refused, match="plane t is a system plane"):
        await do(store, nuspace.cell.transfer(nuspace.Cell.from_id("t"), ROOT))
    with pytest.raises(Refused, match="plane s is a system plane"):
        await do(store, nuspace.cell.transfer(nuspace.Cell.from_id("d"), "s"))
    with pytest.raises(Refused, match="under itself"):
        await do(store, nuspace.cell.transfer(nuspace.Cell.from_id("a"), "c"))
    with pytest.raises(Refused, match="under itself"):
        await do(store, nuspace.cell.transfer(nuspace.Cell.from_id("a"), "a"))
    with pytest.raises(Refused, match="not on"):
        await do(store, nuspace.cell.transfer(nuspace.Cell.from_id("d"), "b", before="a"))
    with pytest.raises(Refused, match="itself"):
        await do(store, nuspace.cell.transfer(nuspace.Cell.from_id("d"), "b", before=nu.Str("d")))
    with pytest.raises(Missing):
        await do(store, nuspace.cell.transfer(nuspace.Cell.from_id("d"), "nope"))
    with pytest.raises(Missing):
        await do(store, nuspace.cell.transfer(nuspace.Cell.from_id("nope"), "a"))
    with pytest.raises(Missing):
        await do(store, nuspace.cell.transfer(nuspace.Cell.from_id("d"), "a", before="nope"))
    with pytest.raises(Removed):
        await do(store, nuspace.cell.transfer(nuspace.Cell.from_id("d"), "e"))
    with pytest.raises(Removed):
        await do(store, nuspace.cell.transfer(nuspace.Cell.from_id("e"), "a"))
    # A name taken in the target: refused, no suffix.
    with pytest.raises(Exists, match="name d is taken in plane a"):
        await do(store, nuspace.cell.transfer(nuspace.Cell.from_id("d"), "a"))
    with pytest.raises(TypeError):
        nuspace.cell.transfer(nuspace.Cell.from_id("d"), "a", before="b", after="b")
    assert await children(store) == ["a", "d", "s"]
    assert await children(store, "a") == ["b", "n"]
    assert await children(store, "d") == ["t"]


async def test_icon_classes_and_meta_stamp_their_node_and_rename_its_entry(store):
    await do(store, plane("a", meta={"x": 1}) >> plane("k", parent="a"))
    await unstamped(store, ROOT, "a", "k")
    await do(store, nuspace.cell.rename(nuspace.Cell.from_id("k"), "Alpha"))
    # The name is the entry's: a's children stamped, no node.
    assert await stamped(store, ROOT, "a", "k") == [False] * 3
    assert await relisted(store, ROOT, "a", "k") == [False, True, False]
    await unstamped(store, ROOT, "a", "k")
    await do(
        store,
        nuspace.cell.set_icon("k", "emoji:🌱") >> nuspace.cell.set_classes("k", ["board"]),
    )
    # k's own slots stamp k alone: nothing travels to a.
    assert await stamped(store, ROOT, "a", "k") == [False, False, True]
    assert await relisted(store, ROOT, "a", "k") == [False] * 3
    await unstamped(store, ROOT, "a", "k")
    await do(store, nuspace.cell.set_meta("a", {"y": 2}))
    assert await stamped(store, ROOT, "a", "k") == [False, True, False]
    assert await relisted(store, ROOT, "a", "k") == [False] * 3
    row = await store.read(nodes["k"].extract())
    assert (row["icon"], row["classes"]) == ("emoji:🌱", ["board"])
    assert await store.read(nodes["a"].meta.extract()) == {"x": 1, "y": 2}
    assert await store.read(nuspace.cell.title(nuspace.Cell.from_id("k"))) == "Alpha"
    with pytest.raises(Refused, match="root"):
        await do(store, nuspace.cell.rename(nuspace.Cell.from_id(ROOT), "top"))
    with pytest.raises(TypeError, match="class"):
        await do(store, nuspace.cell.set_classes("k", [".board"]))
    with pytest.raises(TypeError, match="bare string"):
        await do(store, nuspace.cell.set_classes("k", "board"))
    for op in (
        nuspace.cell.rename(nuspace.Cell.from_id("nope"), "x"),
        nuspace.cell.set_icon("nope", ""),
        nuspace.cell.set_meta("nope", {}),
        nuspace.cell.set_classes("nope", []),
    ):
        with pytest.raises(Missing):
            await do(store, op)


async def test_rename_moves_the_name_index_and_refuses_a_taken_name(store):
    await do(store, plane("a", name="first") >> plane("b", name="taken"))
    await do(store, nuspace.cell.rename(nuspace.Cell.from_id("a"), "second"))
    await do(store, nuspace.cell.rename(nuspace.Cell.from_id("a"), "second"))
    assert await store.read(names[ROOT].ids.extract()) == {"second": "a", "taken": "b"}
    with pytest.raises(Exists, match="name taken is taken"):
        await do(store, nuspace.cell.rename(nuspace.Cell.from_id("a"), "taken"))
    with pytest.raises(Refused, match="names"):
        await do(store, nuspace.cell.rename(nuspace.Cell.from_id("a"), ""))
    with pytest.raises(Refused, match="names"):
        await do(store, nuspace.cell.rename(nuspace.Cell.from_id("a"), nu.Str("a/b")))
    assert await store.read(names[ROOT].ids.extract()) == {"second": "a", "taken": "b"}


async def test_exists_and_title_read_the_entry(store):
    await do(store, plane("a") >> plane("b", name="Bee"))
    assert await store.read(
        nu.List.of(
            nuspace.cell.exists(nuspace.Cell.from_id("a")),
            nuspace.cell.exists(nuspace.Cell.from_id("nope")),
            nuspace.cell.exists(nuspace.Cell.from_id(ROOT)),
        )
    ) == [True, False, True]
    assert await store.read(
        nu.List.of(
            nuspace.cell.title(nuspace.Cell.from_id("a")),
            nuspace.cell.title(nuspace.Cell.from_id("b")),
            nuspace.cell.title(nuspace.Cell.from_id(ROOT)),
        )
    ) == ["a", "Bee", "Untitled"]
    with pytest.raises(Missing, match="no cell nope"):
        await store.read(nuspace.cell.title(nuspace.Cell.from_id("nope")))


async def test_on_children_change_fires_on_a_child(store):
    await do(store, plane("a") >> fixed.cell("a", SRC, id="c1", name="c1"))

    async def fired(watch, write):
        """The watch sees ``write``: its first notification ends the race, before the timeout."""
        writer = nu.Delay(0.05) >> nuspace.atomic(write) >> nu.Park()
        await store.run(nu.Timeout(5, nu.Race(nu.ReactOnce(nuspace.atomic(watch)), writer)))

    await fired(nuspace.plane.on_children_change("a"), plane("k", parent="a"))
    assert is_null(await store.read(Space.entries["a"].children["k"].removed_at))


async def test_add_and_remove_stamp_the_parents_children_and_no_node(store):
    await do(store, plane("a") >> plane("b"))
    await unstamped(store, ROOT, "a", "b")
    await do(store, plane("x", parent="a"))
    assert await stamped(store, ROOT, "a", "b") == [False] * 3
    assert await relisted(store, ROOT, "a", "b") == [False, True, False]
    await unstamped(store, ROOT, "a", "b", "x")
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("x")))
    assert await stamped(store, ROOT, "a", "b", "x") == [False] * 4
    assert await relisted(store, ROOT, "a", "b") == [False, True, False]


async def test_restore_brings_back_the_subtree_where_it_was(store):
    await do(
        store,
        plane("a")
        >> plane("b", parent="a")
        >> plane("z")
        >> fixed.cell("a", SRC, id="ca", name="ca")
        >> fixed.cell("b", SRC, id="cb", name="cb"),
    )
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("cb")))
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("a")))
    await do(store, nuspace.cell.restore(nuspace.Cell.from_id("a")))
    # Back where it was, not at the end.
    assert await children(store) == ["a", "z"]
    for p in ("a", "b", "ca"):
        assert await store.read(nuspace.cell.exists(nuspace.Cell.from_id(p))) is True
    assert await store.read(names[ROOT].ids.extract()) == {"a": "a", "z": "z"}
    # Removed by itself before: it stays removed.
    assert await store.read(nuspace.cell.exists(nuspace.Cell.from_id("cb"))) is False
    assert await store.read(nu.list(Space.removed.keys())) == ["b/cb"]


async def test_restore_refuses_and_writes_nothing(store):
    await do(
        store,
        plane("a")
        >> plane("b", parent="a")
        >> plane("c", parent="b")
        >> fixed.cell("c", SRC, id="cc", name="cc"),
    )
    with pytest.raises(Missing):
        await do(store, nuspace.cell.restore(nuspace.Cell.from_id("nope")))
    with pytest.raises(Refused, match="not removed"):
        await do(store, nuspace.cell.restore(nuspace.Cell.from_id("a")))
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("b")))
    await do(store, nuspace.cell.remove(nuspace.Cell.from_id("a")))
    # Under a removed parent: the parent comes back first.
    with pytest.raises(Removed, match="plane a is removed"):
        await do(store, nuspace.cell.restore(nuspace.Cell.from_id("b")))
    await do(store, nuspace.cell.restore(nuspace.Cell.from_id("a")))
    # Went with b: b is what comes back.
    with pytest.raises(Refused, match="went with b"):
        await do(store, nuspace.cell.restore(nuspace.Cell.from_id("c")))
    with pytest.raises(Refused, match="went with b"):
        await do(store, nuspace.cell.restore(nuspace.Cell.from_id("cc")))
    # Its name taken since: refused, no suffix.
    await do(store, plane("other", parent="a", name="b"))
    with pytest.raises(Exists, match="name b is taken in plane a"):
        await do(store, nuspace.cell.restore(nuspace.Cell.from_id("b")))
    assert await store.read(Space.entries["a"].children["b"].removed_at.exists()) is True
    assert await children(store, "a") == ["other"]


async def test_add_with_a_prog_records_a_spec_name_given(store):
    await do(store, plane("p1", spec="nudemos.jobs"))
    assert await store.read(Space.nodes["p1"].spec) == "nudemos.jobs"
    assert await store.read(nu.list(Space.indexes.by_spec["nudemos.jobs"].ids.keys())) == ["p1"]
    await do(store, plane("p2"))
    assert await store.read(Space.nodes["p2"].spec) == ""
