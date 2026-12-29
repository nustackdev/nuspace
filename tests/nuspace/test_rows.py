"""The rules of the rows of a Page, in plain Python."""

from __future__ import annotations

import copy

import pytest

import nu
from nuspace.page.arrangement.rows import Placed, Reordered, Shown, placed, problem, shown


def block(id):
    return {"kind": "block", "block": id}


def strip(*columns, shares=None):
    """Columns side by side, each a text with a letter for each Block. Evenly wide when left out."""
    shares = shares or [1 / len(columns)] * len(columns)
    each = zip(columns, shares, strict=True)
    return {"kind": "strip", "columns": [{"blocks": list(ids), "share": s} for ids, s in each]}


def seen(rows):
    """``a [b|cd]``: a Block alone, and a strip of two columns."""
    return " ".join(
        row["block"]
        if row["kind"] == "block"
        else "[" + "|".join("".join(column["blocks"]) for column in row["columns"]) + "]"
        for row in rows
    )


def test_rows_with_the_blocks_there_are_stay_as_they_are():
    rows = [strip("ac", "b", shares=[0.3, 0.7]), block("d")]
    assert shown(rows, "dcba") == rows
    assert shown([], "abc") == [block("a"), block("b"), block("c")]
    assert shown([], []) == []


def test_what_is_gone_leaves_its_strip_in_order():
    rows = [block("a"), strip("bc", "d", shares=[0.6, 0.4]), strip("e", "f")]
    assert seen(shown(rows, "bcdef")) == "[bc|d] [e|f]"
    # The column goes, and the others get its share.
    assert shown(rows, "abcef")[1] == strip("bc", shares=[1.0])
    # The last one of a strip is alone, and an empty strip goes.
    assert shown(rows, "adef")[1] == block("d")
    assert seen(shown(rows, "aef")) == "a [e|f]"
    three = shown([strip("a", "b", "c", shares=[0.2, 0.2, 0.6])], "ac")
    assert [c["share"] for c in three[0]["columns"]] == pytest.approx([0.25, 0.75])


def test_each_block_is_there_once_and_new_ones_come_last():
    assert seen(shown([strip("a", "b"), block("a"), strip("bc", "d")], "abcd")) == "[a|b] [c|d]"
    assert shown([strip("aa", "b")], "ab") == [strip("a", "b")]
    assert seen(shown([strip("a", "b")], "cadb")) == "[a|b] c d"
    assert seen(shown([{"kind": "x"}, block("b"), {**block("a"), "id": "x"}], "ab")) == "b a"


def test_new_ones_go_below_the_block_they_are_asked_for_at():
    rows = [block("a"), strip("bc", "d"), block("e")]
    assert seen(placed(rows, "abcde", "xy", "a")) == "a x y [bc|d] e"
    assert seen(placed(rows, "abcde", "x")) == "x a [bc|d] e"
    assert seen(placed(rows, "abcde", "x", "nope")) == "a [bc|d] e x"
    # In a strip they go into the column.
    assert seen(placed(rows, "abcde", "xy", "b")) == "a [bxyc|d] e"
    assert seen(placed(rows, "abcde", "x", "d")) == "a [bc|dx] e"
    # Below the last one of all there is room for a row, also when it is in a strip.
    assert seen(placed(rows[:2], "abcd", "x", "d")) == "a [bc|d] x"
    # Those that are in no row have their places by then.
    assert seen(placed([block("a")], "abc", "x", "b")) == "a b x c"


def test_what_is_gone_keeps_its_place():
    rows = [block("a"), strip("b", "c"), block("d")]
    left = placed(rows, "bd")
    assert left == rows
    assert seen(shown(left, "bd")) == "b d"
    # On the screen ``b`` is alone, so what is added below it gets a row.
    more = placed(left, "bd", "x", "b")
    assert seen(shown(more, "bdx")) == "b x d"
    assert seen(shown(more, "abcdx")) == "a [b|c] x d"
    # The last one on the screen is the last, whatever was below it.
    assert seen(shown(placed(rows, "abc", "x", "c"), "abcx")) == "a [b|c] x"


def test_nothing_given_is_changed():
    rows = [strip("ax", "b"), block("a"), strip("c", shares=[1])]
    before = copy.deepcopy(rows)
    first = placed(shown(rows, "abcd"), "abcd", "e", "a")
    first[0]["columns"][0]["blocks"].append("z")
    assert rows == before


@pytest.mark.parametrize(
    "wrong",
    [
        None,
        {},
        "ab",
        ["a"],
        [{"kind": "block"}],
        [block("")],
        [block(1)],
        [{**block("a"), "id": "x"}],
        [{"kind": "cell", "block": "a"}],
        [{"kind": "strip", "columns": []}],
        [{"kind": "strip", "columns": ["a"]}],
        [strip("", "a")],
        [strip("a", "b", shares=[0.5, 0.4])],
        [strip("a", "b", shares=[0, 1])],
        [strip("a", "b", shares=[-1, 2])],
        [strip("a", "b", shares=["1", 0])],
        [strip("a", shares=[True])],
        [strip("a", shares=[float("nan")])],
    ],
)
def test_what_is_no_row_is_refused(wrong):
    assert problem(wrong)
    with pytest.raises(ValueError, match="row"):
        nu.run(Reordered(wrong, ["a", "b"]))


def test_the_same_in_a_term():
    rows = [strip("a", "b", "c", shares=[0.3333, 0.3333, 0.3333])]
    assert problem(rows) == ""
    assert nu.run(Reordered(rows, ["a", "b", "c", "d"]))[0] == [*rows, block("d")]
    assert nu.run(Shown(rows, ["c"]))[0] == [block("c")]
    assert nu.run(Placed(rows, ["a", "b", "c"], ["x"], None))[0] == [block("x"), *rows]
