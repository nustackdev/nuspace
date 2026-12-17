"""The store layout: roots, records, named slots, views, and a fresh space's stores made at open.

Build-only checks first (slots and views), then the stores on both backends:
init makes every fixed container and the root plane ``/`` once, refuses another
format, and the named slots at dynamic levels read and write by plain
navigation.
"""

from __future__ import annotations

import pickle
import sqlite3
import subprocess
import sys

import pytest
from _support.entities import Note
from virtuals.container import ContainerNotFoundError

import nu
import nustd.kv
from nu.lang import is_null
from nuspace.entity import collection
from nuspace.entity.refs import nodes
from nuspace.errors import Refused
from nuspace.kernel import seed_live
from nuspace.shapes import (
    FORMAT,
    NOOP,
    OUT_CAP,
    ROOT,
    Children,
    Entry,
    Indexes,
    Info,
    Node,
    Removal,
    Run,
    RunIndexes,
    Space,
    State,
    Ticket,
)
from nuspace.shapes.stores import SPACE_STORE, STATE_STORE
from nuspace.space.local.layout import STORES as PLACES
from nuspace.web.shapes import RECENTS_CAP, Conn, Desk, Slot, Tab, Web
from nuspace.web.stores import CONN_STORE, WEB_STORE


#: Run every ``store`` test on both backends: in memory, and the space's sqlite files.
STORES = ("memory", "sqlite")

HISTORY = Space.run_indexes.history
LIVE = Space.run_indexes.live
LIVE_BY_NODE = Space.run_indexes.live_by_node


class Counter(nu.Shape):
    """A program's own shape, as a cell declares it: no scope base."""

    value = nustd.kv.IntRef.slot()


def slots(shape: type[nu.Shape]) -> set[str]:
    return set(shape._slots)


# --- Layout ---------------------------------------------------------------------------------


def test_each_store_has_its_own_root_and_local_gives_it_a_file_and_channel():
    stores = (SPACE_STORE, STATE_STORE, WEB_STORE, CONN_STORE)
    assert [(s.root, PLACES[s.root].file, PLACES[s.root].channel) for s in stores] == [
        (Space, "store/space.db", "nuspace.space"),
        (State, "store/state.db", "nuspace.state"),
        (Web, "devices/web/web_state.db", "nuspace.web"),
        (Conn, "devices/web/conn.db", "nuspace.conn"),
    ]


def test_a_devices_stores_load_without_the_host():
    """The host opens the devices, never the other way round: a fresh import keeps them apart."""
    check = (
        "import sys, nuspace.web.stores; "
        "sys.exit(any(m.startswith('nuspace.space') for m in sys.modules))"
    )
    assert subprocess.run([sys.executable, "-c", check], check=False).returncode == 0  # noqa: S603


def test_a_node_has_no_version_so_a_reader_left_on_it_fails_at_build():
    # Stamps live on their own Shape: ``prog_version``, ``modified_at``; a plane keeps its live counts.
    with pytest.raises(AttributeError, match="no slot 'version'"):
        _ = Space.nodes["x"].version


def test_the_roots_and_records_carry_the_slots_of_the_data_model():
    assert slots(Space) == {
        "info",
        "nodes",
        "entries",
        "indexes",
        "removed",
        "tickets",
        "runs",
        "run_indexes",
    }
    assert slots(Info) == {"format", "path", "created_at", "throwaway", "opened_at"}
    # Everything a cell is but its name; no key, no backend, no parent.
    assert slots(Node) == {
        "kind",
        "prog",
        "fabrics",
        "classes",
        "system",
        "icon",
        "meta",
        "prog_version",
        "spec",
        "created_at",
        "modified_at",
    }
    assert slots(Children) == {"children", "cell_count", "plane_count"}
    assert slots(Entry) == {"name", "removed_at"}
    assert slots(Indexes) == {"by_node", "by_name", "by_spec", "planes", "cells", "child_planes"}
    assert slots(Removal) == {"container", "node"}
    assert slots(Ticket) == {"parent", "node", "version", "requested_at"}
    # One shape at every level: identity, top level only, placement, attempt, history, control, children.
    assert slots(Run) == {
        *("parent", "node", "parent_run", "root", "created_at"),
        *("by", "env"),
        *("manager", "carrier"),
        *("attempt", "version", "ran", "state", "exit", "error", "out", "started_at", "ended_at"),
        "attempts",
        *("token", "stopped_at", "interrupt_at", "kill_at"),
        *("children", "live_children", "failed_children"),
    }
    assert slots(RunIndexes) == {"history", "live", "live_by_node", "live_by"}
    assert slots(State) == {"nodes", "entities"}
    assert slots(Web) == {"recents", "desks", "desks_seeded", "roles"}
    assert slots(Desk) == {"name", "entries"}
    assert slots(Tab) == {"order", "slots", "watched", "expanded", "tray"}
    assert slots(Slot) == {"plane", "params", "run", "restart", "opened", "viewer", "window"}


def test_every_collection_gets_the_view_that_fits_how_it_is_read():
    kv = nustd.kv
    picked = {
        # point-read records and indexes: plain dicts
        "nodes": (Space.nodes, kv.DictRef),
        "entries": (Space.entries, kv.DictRef),
        "by_name": (Space.indexes.by_name["p"].ids, kv.DictRef),
        "tickets": (Space.tickets, kv.DictRef),
        "runs": (Space.runs, kv.DictRef),
        "a run's children": (Space.runs["r"].children, kv.DictRef),
        "roles": (Web.roles, kv.DictRef),
        "slots": (Conn.connections["s"].slots, kv.DictRef),
        # uncapped user-ordered lists
        "a plane's entries": (Space.entries["p"].children, kv.OrderedDictRef),
        "a plane's child planes": (Space.indexes.child_planes["p"].ids, kv.OrderedDictRef),
        "desks": (Web.desks, kv.OrderedDictRef),
        "desk items": (Web.desks["d"].entries, kv.OrderedDictRef),
        "tray commands": (Conn.connections["s"].tray, kv.OrderedDictRef),
        "a node's entities": (collection(Note, "c"), kv.OrderedDictRef),
        # append-only paged lists
        "by_node": (Space.indexes.by_node["c"].ids, kv.LogDictRef),
        "by_spec": (Space.indexes.by_spec["s"].ids, kv.LogDictRef),
        "planes": (Space.indexes.planes, kv.LogDictRef),
        "cells": (Space.indexes.cells, kv.LogDictRef),
        "removed": (Space.removed, kv.LogDictRef),
        "a node's runs": (HISTORY["p"].ids, kv.LogDictRef),
        # State: each level lists its own ids only
        "node state": (State.nodes, kv.LogDictRef),
        "entities": (State.entities, kv.LogDictRef),
        "a kind's nodes": (nodes("k"), kv.LogDictRef),
        # live sets and folds: dicts of bool
        "live runs": (LIVE, kv.DictRef),
        "a node's live runs": (LIVE_BY_NODE["p"].ids, kv.DictRef),
        "a run's live children": (Space.runs["r"].live_children, kv.DictRef),
        "a run's failed children": (Space.runs["r"].failed_children, kv.DictRef),
        "expanded": (Conn.connections["s"].expanded, kv.DictRef),
        # small user lists
        "recents": (Web.recents, kv.PrimitiveListRef),  # cell chains, each a list
        "order": (Conn.connections["s"].order, kv.ListRef),
        # capped logs
        "a run's out": (Space.runs["r"].out, kv.RingRef),
        "a run's past attempts": (Space.runs["r"].attempts, kv.RingRef),
    }
    wrong = {
        name: type(ref).__name__ for name, (ref, view) in picked.items() if type(ref) is not view
    }
    assert wrong == {}
    assert RECENTS_CAP == 50


def test_a_placed_state_chain_routes_to_the_state_store_and_survives_a_pickle():
    placed = Counter.value.with_parent(State.nodes["c1"])
    assert nu.shape.root_shape(placed) is State
    back = pickle.loads(pickle.dumps(placed))  # noqa: S301 -- our own term, as a worker gets it
    assert nu.shape.root_shape(back) is State


# --- A fresh space -------------------------------------------------------------------------


async def test_a_fresh_space_gets_its_format_and_every_fixed_container(store):
    info = await store.read(Space.info.extract())
    assert info["format"] == FORMAT
    assert isinstance(info["created_at"], float)
    empty = [
        Space.nodes["nothing"].exists(),
        Space.nodes.contains("nothing"),
        nu.Not(Space.entries[ROOT].children),
        nu.Not(Space.indexes.by_node),
        nu.Not(Space.indexes.by_spec),
        nu.Not(Space.indexes.by_name[ROOT].ids),
        nu.Not(Space.removed),
        nu.Not(Space.tickets),
        nu.Not(Space.runs),
        nu.Not(HISTORY),
        nu.Not(LIVE),
        nu.Not(LIVE_BY_NODE),
        nu.Not(State.nodes),
        nu.Not(State.entities),
        nu.Not(Web.recents),
        nu.Not(Web.desks),
        nu.Not(Conn.connections),
    ]
    assert await store.read(nu.List.of(*empty)) == [False, False, *([True] * (len(empty) - 2))]


async def test_the_root_plane_is_made_once_system_with_a_noop_prog_and_no_entry(store):
    root = await store.read(Space.nodes[ROOT].extract())
    assert root.pop("created_at") == root.pop("modified_at")
    assert root == {
        "kind": "plane",
        "prog": NOOP,
        "fabrics": [],
        "classes": [],
        "system": True,
        "icon": "",
        "meta": {},
        "prog_version": 1,
        "spec": "",
    }
    assert await store.read(nu.list(Space.nodes.keys())) == [ROOT]
    # Nothing contains it: no entry, no parent.
    assert await store.read(Space.indexes.by_node.contains(ROOT)) is False
    assert await store.read(Space.entries.contains(ROOT)) is True


async def test_init_again_keeps_what_is_there(store):
    created = await store.read(Space.info.created_at)
    await store.run(
        nustd.kv.atomic(
            Space.entries[ROOT].children.set_item("p1", {"name": "notes"})
            >> Space.nodes[ROOT].icon.set("lucide:home")
            >> Space.indexes.by_name[ROOT].ids.set_item("notes", "p1")
        )
        >> nustd.kv.atomic(Web.recents.append("p1"))
    )
    await store.run(nustd.kv.atomic(SPACE_STORE.init()) >> nustd.kv.atomic(WEB_STORE.init()))
    assert await store.read(Space.info.created_at) == created
    assert await store.read(nu.list(Space.entries[ROOT].children.keys())) == ["p1"]
    assert await store.read(Space.nodes[ROOT].icon) == "lucide:home"
    assert await store.read(Space.indexes.by_name[ROOT].ids["notes"]) == "p1"
    assert await store.read(Web.recents.iter().to_list()) == ["p1"]


async def test_a_store_of_another_format_is_refused(store):
    await store.run(nustd.kv.atomic(Space.info.format.set(FORMAT + 1)))
    with pytest.raises(Refused, match="another store format"):
        await store.run(nustd.kv.atomic(SPACE_STORE.init()))
    assert await store.read(Space.info.format) == FORMAT + 1


async def test_live_cleared_at_open_is_made_again_empty(store):
    await store.run(
        nustd.kv.atomic(LIVE.set_item("r1", True) >> LIVE_BY_NODE["p1"].ids.set_item("r1", True))
    )
    await store.run(nustd.kv.atomic(LIVE.erase() >> LIVE_BY_NODE.erase()))
    assert await store.read(LIVE.exists()) is False
    await store.run(nustd.kv.atomic(seed_live()))
    assert await store.read(nu.List.of(nu.Not(LIVE), nu.Not(LIVE_BY_NODE))) == [True, True]


async def test_the_store_files_sit_where_the_layout_says(disk):
    root = disk.path
    for store in (SPACE_STORE, STATE_STORE, WEB_STORE, CONN_STORE):
        with sqlite3.connect(f"{root}/{PLACES[store.root].file}") as db:
            assert db.execute("select count(*) from sqlite_master").fetchone()[0] > 0
    assert await disk.read(Space.info.format) == FORMAT


# --- Named slots at dynamic levels -----------------------------------------------------------


async def test_history_is_a_nodes_runs_in_add_order(store):
    await store.run(
        nustd.kv.atomic(
            HISTORY["p1"].ids.set_item("r1", True)
            >> HISTORY["p1"].ids.set_item("r2", True)
            >> Space.runs["r1"].children.set_item("c1", "r3")
        )
    )
    assert await store.read(HISTORY["p1"].ids.keys(limit=10)) == ["r1", "r2"]
    assert await store.read(HISTORY["p1"].ids.reversed_keys(limit=1)) == ["r2"]
    assert await store.read(HISTORY["p1"].ids.last()) == "r2"
    # Children by cell: the child Run's id.
    assert await store.read(Space.runs["r1"].children["c1"]) == "r3"
    # A node never run has no list: the newest run is the default asked for, else a raise.
    assert is_null(await store.read(HISTORY["p9"].ids.last(default=nu.NullForm())))
    with pytest.raises(ContainerNotFoundError):
        await store.read(HISTORY["p9"].ids.last())


async def test_live_sets_add_drop_and_read_empty_in_one_seek(store):
    runs = Space.runs["r1"].live_children
    await store.run(nustd.kv.atomic(runs.set_item("c1", True) >> runs.set_item("c2", True)))
    await store.run(nustd.kv.atomic(runs.del_item("c1")))
    assert await store.read(nu.list(runs.keys())) == ["c2"]
    await store.run(nustd.kv.atomic(runs.del_item("c2")))
    assert await store.read(nu.Not(runs)) is True
    with pytest.raises(KeyError):
        await store.run(nustd.kv.atomic(runs.del_item("c2")))


async def test_the_newest_node_of_a_spec_is_one_seek(store):
    made = Space.indexes.by_spec["nulog.board"].ids
    await store.run(nustd.kv.atomic(made.set_item("p1", True) >> made.set_item("p2", True)))
    assert await store.read(made.last()) == "p2"
    assert await store.read(Space.indexes.by_spec["never"].ids.last(default="")) == ""


async def test_a_plane_lists_its_entries_in_order_and_a_removal_logs_one_line(store):
    listed = Space.entries["p1"].children
    await store.run(
        nustd.kv.atomic(
            listed.set_item("c1", {"name": "one"})
            >> listed.set_item("c3", {"name": "three"})
            >> listed.insert_before("c3", "c2", {"name": "two"})
            >> listed["c1"].removed_at.set(1.0)
            >> Space.removed.set_item("p1/c1", {"container": "p1", "node": "c1"})
        )
    )
    assert await store.read(nu.list(listed.keys())) == ["c1", "c2", "c3"]
    assert await store.read(listed["c2"].extract()) == {"name": "two"}
    assert await store.read(Space.removed.reversed_keys(limit=1)) == ["p1/c1"]


async def test_a_programs_shape_sits_on_a_nodes_state_through_with_parent(store):
    mine = Counter.value.with_parent(State.nodes["c1"])
    theirs = Counter.value.with_parent(State.nodes["c2"])
    shared = Counter.value.with_parent(State.nodes["p1"])
    space = Counter.value.with_parent(State.nodes[ROOT])
    await store.run(nustd.kv.atomic(mine.set(1) >> theirs.set(2) >> shared.set(3) >> space.set(4)))
    assert await store.read(nu.List.of(mine, theirs, shared, space)) == [1, 2, 3, 4]
    assert await store.read(State.nodes.extract()) == {
        "c1": {"value": 1},
        "c2": {"value": 2},
        "p1": {"value": 3},
        ROOT: {"value": 4},
    }


async def test_a_name_read_from_space_places_a_state_chain(store):
    names = Space.indexes.by_name["p1"].ids
    by_name = Counter.value.with_parent(State.nodes[names["summary"]])
    await store.run(nustd.kv.atomic(names.set_item("summary", "c7")))
    await store.run(nustd.kv.atomic(by_name.set(5)))
    assert await store.read(Counter.value.with_parent(State.nodes["c7"])) == 5
    gone = Counter.value.with_parent(State.nodes[names["gone"]])
    with pytest.raises(nustd.kv.NullAddressError):
        await store.read(gone)
    with pytest.raises(nustd.kv.NullAddressError):
        await store.run(nustd.kv.atomic(gone.set(1)))


async def test_a_runs_output_keeps_the_last_entries(store):
    out = Space.runs["r1"].out
    lines = [[float(i), "stdout", f"line {i}"] for i in range(OUT_CAP + 5)]
    await store.run(nustd.kv.atomic(out.extend(lines)))
    kept = await store.read(out.iter().to_list())
    assert len(kept) == OUT_CAP
    assert kept[0] == lines[5]
    assert kept[-1] == lines[-1]


async def test_a_tab_keeps_its_slot_order_apart_from_each_slots_data(store):
    tab = Conn.connections["s1"]
    await store.run(
        nustd.kv.atomic(
            tab.order.set(["p1", "p2"])
            >> tab.slots["p1"].plane.set("pl1")
            >> tab.slots["p2"].plane.set("pl1")
            >> tab.slots["p1"].params.set({"row": "r1"})
            >> tab.slots["p1"].run.set("run1")
            >> tab.slots["p2"].restart.set("t1")
            >> tab.expanded.set_item("p1", True)
        )
    )
    await store.run(nustd.kv.atomic(tab.order.set(["p2", "p1"])))
    assert await store.read(tab.order.iter().to_list()) == ["p2", "p1"]
    assert await store.read(tab.slots["p1"].params) == {"row": "r1"}
    assert await store.read(tab.slots["p2"].plane) == "pl1"
    assert is_null(await store.read(tab.slots["p2"].run))
    assert await store.read(tab.expanded.contains("p1")) is True
