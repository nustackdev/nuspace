"""Text search over State: a cell's marked strings indexed as it writes them, found, checked, told.

- the rewrite: only a set or an erase on an ``IndexedStrRef`` leaf under
  State is wrapped; a whole item set and a marked leaf elsewhere are not;
- what a hit's path names (``where``);
- end to end on a kernel, a cell async and on a worker of its own: a
  marked string found, a plain one not, an erased one gone, an item erased
  whole dropped when a query meets it, an entity hit drawn with its kind's
  ``str``, a write the kernel makes or a whole item set not indexed;
- local's wiring: ``store/search.db`` in the data dir, bound by ``local.open``.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from _support.entities import Note
from _support.kernel import ended, only_cell, opened

import nu
import nuspace
import nustd.kv
from nuspace.search import ENTITY, STATE, indexed, where
from nuspace.shapes import EXIT_OK, ROOT
from nuspace.space import local
from nuspace.space.blocks.meta import DATA_DIR
from nuspace.space.local.layout import SEARCH_FILE
from nuspace.utils.tree import chain_of, path_of
from nustd.search import SQLiteBackend


pytestmark = pytest.mark.timeout(60)


class Memo(nu.Shape):
    """A cell's state, as the programs below declare it: one searchable slot, one not."""

    title = nuspace.IndexedStrRef.slot()
    plain = nustd.kv.StrRef.slot()


_HEAD = """
import nu
import nustd.kv
import nuspace
from _support.entities import Note


class Memo(nu.Shape):
    title = nuspace.IndexedStrRef.slot()
    plain = nustd.kv.StrRef.slot()


def out():
    me = nuspace.Cell.from_entry(nuspace.Here.cell)
    mine = me.state(Memo)
    notes = me.collection(Note)
"""


def prog(*lines: str) -> str:
    """A program with ``Memo`` and ``Note`` at hand, whose ``out`` runs ``lines``."""
    return _HEAD + "".join(f"    {line}\n" for line in lines)


#: A marked title and a plain string, one commit.
WRITES = prog(
    'return nuspace.atomic(mine.title.set("Groceries for the week") >> mine.plain.set("hidden words"))'
)

#: A marked title written, then erased in a commit of its own.
ERASES = prog(
    'written = nuspace.atomic(mine.title.set("Short lived errand"))',
    "return written >> nuspace.atomic(mine.title.erase())",
)

#: A note kept, then its whole item erased: its leaf is never told.
ERASES_ITEM = prog(
    'kept = nuspace.atomic(notes["k1"].body.set("Ripe tomatoes"))',
    'return kept >> nuspace.atomic(notes["k1"].erase())',
)

#: A note set whole through its item, its marked body inside.
SETS_ITEM = prog('return nuspace.atomic(notes["k1"].set({"body": "Whole item words"}))')

#: A note kept, searchable through its body.
KEEPS_NOTE = prog('return nuspace.atomic(notes["k1"].body.set("Ripe tomatoes from the market"))')


def _file(data: str | Path) -> SQLiteBackend:
    """The space's index file under ``data``, opened as a plain backend."""
    backend = SQLiteBackend(Path(data) / SEARCH_FILE)
    backend.open()
    return backend


def _held(data: str | Path, q: str) -> list[tuple]:
    """The logical paths the index file holds for ``q``, unchecked."""
    backend = _file(data)
    try:
        return [hit.logical for hit in backend.query(q, limit=50).hits]
    finally:
        backend.close()


async def _ran(k, src: str, core: str) -> str:
    """A plane running one cell of ``src`` once, to its end: the cell's id."""
    p, (c,) = await k.plane(src, core=core)
    r = await k.start(p)
    row = await k.run_row(r, ended, 20.0)
    assert only_cell(row)["exit"] == EXIT_OK, only_cell(row)
    return c


# --- the rewrite --------------------------------------------------------------------------


def _wrapped(term: nu.Nu) -> list[type]:
    """The index brackets in ``term``, in tree order."""
    return [
        type(n) for n in nu.tree.preorder(term) if isinstance(n, nustd.kv.Index | nustd.kv.Unindex)
    ]


def test_only_a_marked_leafs_set_and_erase_are_wrapped():
    memo = nuspace.Cell.from_id("c1").state(Memo)
    term = memo.title.set("a") >> memo.plain.set("b") >> memo.title.erase() >> memo.plain.erase()
    assert _wrapped(indexed(term)) == [nustd.kv.Index, nustd.kv.Unindex]


def test_a_term_with_no_marked_leaf_gets_no_bracket():
    memo = nuspace.Cell.from_id("c1").state(Memo)
    assert _wrapped(indexed(nuspace.atomic(memo.plain.set("b") >> memo.title.exists()))) == []


def test_a_whole_item_set_gets_no_bracket():
    notes = nuspace.Cell.from_id("c1").collection(Note)
    term = notes["k1"].set({"body": "whole"}) >> notes["k1"].erase()
    assert _wrapped(indexed(term)) == []


class Elsewhere(nu.Shape):
    """A store of its own, not State, with a marked slot."""

    title = nuspace.IndexedStrRef.slot()


def test_a_marked_leaf_outside_state_gets_no_bracket():
    term = Elsewhere.title.set("a") >> Elsewhere.title.erase()
    assert _wrapped(indexed(term)) == []


def test_a_plain_str_ref_is_no_marked_one():
    assert issubclass(nuspace.IndexedStrRef, nustd.kv.StrRef)
    assert not issubclass(nustd.kv.StrRef, nuspace.IndexedStrRef)


def test_load_ends_with_the_rewrite():
    (outer,) = nuspace.load(["root", "c1"])._children
    # The selectors' transform inside, the rewrite a step of its own after it.
    assert isinstance(outer, nu.MTransform)
    assert outer._children[1].value == (indexed,)


# --- where ------------------------------------------------------------------------------


def test_where_tells_an_entity_from_a_cells_state():
    assert where(("entities", "testing.Note", "c1", "k1", "body")) == {
        "at": ENTITY,
        "node": "c1",
        "kind": "testing.Note",
        "key": "k1",
        "field": ["body"],
    }
    assert where(["nodes", "c1", "title"]) == {"at": STATE, "node": "c1", "field": ["title"]}


@pytest.mark.parametrize("logical", [(), ("nodes",), ("entities", "k", "n"), ("other", "x")])
def test_where_refuses_a_path_state_keeps_no_leaf_at(logical):
    with pytest.raises(ValueError, match="no leaf of State"):
        where(logical)


# --- end to end on a kernel -------------------------------------------------------------


@pytest.mark.parametrize("core", ["async", "mp"])
async def test_a_cells_marked_string_is_found_and_a_plain_one_is_not(tmp_path, core):
    k = await opened(data=str(tmp_path / ".nuspace"))
    try:
        c = await _ran(k, WRITES, core)
        page = await k.read(nuspace.search.found("groc week"))
        (hit,) = page["hits"]
        assert page["cursor"] is None
        assert hit["logical"] == ("nodes", c, "title")
        assert (hit["at"], hit["node"], hit["field"]) == (STATE, c, ["title"])
        assert hit["path"] == await k.read(path_of(chain_of(c)))
        assert hit["label"] == hit["path"]
        assert any(matched and text.lower() == "groceries" for text, matched in hit["snippet"])
        assert (await k.read(nuspace.search.found("hidden")))["hits"] == []
    finally:
        await k.close()


@pytest.mark.parametrize("core", ["async", "mp"])
async def test_an_erased_marked_string_leaves_the_index(tmp_path, core):
    data = tmp_path / ".nuspace"
    k = await opened(data=str(data))
    try:
        await _ran(k, ERASES, core)
        assert _held(data, "errand") == []
        assert (await k.read(nuspace.search.found("errand")))["hits"] == []
    finally:
        await k.close()


@pytest.mark.parametrize("core", ["async", "mp"])
async def test_an_item_erased_whole_is_dropped_when_a_query_meets_it(tmp_path, core):
    data = tmp_path / ".nuspace"
    k = await opened(data=str(data))
    try:
        c = await _ran(k, ERASES_ITEM, core)
        # The leaf was never told: the index still holds it.
        assert _held(data, "tomatoes") == [("entities", "testing.Note", c, "k1", "body")]
        assert (await k.read(nuspace.search.found("tomatoes")))["hits"] == []
        assert _held(data, "tomatoes") == []
    finally:
        await k.close()


@pytest.mark.parametrize("core", ["async", "mp"])
async def test_a_whole_item_set_is_not_indexed(tmp_path, core):
    data = tmp_path / ".nuspace"
    k = await opened(data=str(data))
    try:
        c = await _ran(k, SETS_ITEM, core)
        assert (
            await k.read(nuspace.Cell.from_id(c).collection(Note)["k1"].body) == "Whole item words"
        )
        assert _held(data, "whole") == []
    finally:
        await k.close()


async def test_a_write_the_kernel_makes_is_not_indexed(tmp_path):
    data = tmp_path / ".nuspace"
    k = await opened(data=str(data))
    try:
        await k.do(nuspace.Cell.from_id(ROOT).state(Memo).title.set("Kernel side words"))
        assert await k.read(nuspace.Cell.from_id(ROOT).state(Memo).title) == "Kernel side words"
        assert _held(data, "kernel") == []
    finally:
        await k.close()


@pytest.mark.parametrize("core", ["async", "mp"])
async def test_an_entity_hit_is_drawn_with_its_kinds_str(tmp_path, core):
    k = await opened(data=str(tmp_path / ".nuspace"))
    try:
        c = await _ran(k, KEEPS_NOTE, core)
        (hit,) = (await k.read(nuspace.search.found("tomat")))["hits"]
        assert (hit["at"], hit["kind"], hit["node"], hit["key"]) == (
            ENTITY,
            "testing.Note",
            c,
            "k1",
        )
        assert hit["field"] == ["body"]
        assert hit["label"] == "Ripe tomatoes from the market"
        assert hit["path"] == await k.read(path_of(chain_of(c)))
    finally:
        await k.close()


async def test_pages_follow_the_cursor(tmp_path):
    k = await opened(data=str(tmp_path / ".nuspace"))
    try:
        p, cells = await k.plane(WRITES, WRITES, WRITES)
        r = await k.start(p)
        await k.run_row(r, ended, 20.0)
        first = await k.read(nuspace.search.found("groceries", limit=2))
        assert len(first["hits"]) == 2
        assert first["cursor"] is not None
        rest = await k.read(nuspace.search.found("groceries", limit=2, after=first["cursor"]))
        assert len(rest["hits"]) == 1
        assert rest["cursor"] is None
        nodes = {hit["node"] for hit in first["hits"] + rest["hits"]}
        assert nodes == set(cells)
    finally:
        await k.close()


# --- local's wiring ---------------------------------------------------------------------


async def test_local_open_binds_the_index_file_in_the_data_dir(tmp_path):
    root = tmp_path / "space"
    await nu.arun(local.init(root))
    memo = nuspace.Cell.from_id(ROOT).state(Memo)
    await nu.arun(local.open(root, body=indexed(nuspace.atomic(memo.title.set("Space wide memo")))))
    data = root / DATA_DIR
    assert (data / SEARCH_FILE).is_file()
    assert _held(data, "memo") == [("nodes", ROOT, "title")]
