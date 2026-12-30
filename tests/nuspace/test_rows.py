"""The rules of the rows of a Page, in plain Python."""

from __future__ import annotations

import copy
import random

import pytest

import nu
from nuspace.page.arrangement.changes import changes
from nuspace.page.arrangement.rows import (
    Held,
    Named,
    Placed,
    Problem,
    Reflowed,
    Shown,
    Without,
    held,
    named,
    placed,
    problem,
    reflowed,
    shown,
    without,
)
from nuspace.page.arrangement.window import around, holding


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
    assert seen(placed(rows, "abcde", "xy", {"after": "a"})) == "a x y [bc|d] e"
    assert seen(placed(rows, "abcde", "x")) == "a [bc|d] e x"
    # Above the row that a Block is in, also when it is in a strip.
    assert seen(placed(rows, "abcde", "xy", {"before": "a"})) == "x y a [bc|d] e"
    assert seen(placed(rows, "abcde", "x", {"before": "c"})) == "a x [bc|d] e"
    assert seen(placed(rows, "abcde", "x", {"before": "nope"})) == "a [bc|d] e x"
    assert seen(placed(rows, "abcde", "x", {"after": "nope"})) == "a [bc|d] e x"
    # In a strip they go into the column.
    assert seen(placed(rows, "abcde", "xy", {"after": "b"})) == "a [bxyc|d] e"
    assert seen(placed(rows, "abcde", "x", {"after": "d"})) == "a [bc|dx] e"
    # Below the last one of all there is room for a row, also when it is in a strip.
    assert seen(placed(rows[:2], "abcd", "x", {"after": "d"})) == "a [bc|d] x"
    # Those that are in no row have their places by then.
    assert seen(placed([block("a")], "abc", "x", {"after": "b"})) == "a b x c"


def test_what_is_gone_keeps_its_place():
    rows = [block("a"), strip("b", "c"), block("d")]
    left = placed(rows, "bd")
    assert left == rows
    assert seen(shown(left, "bd")) == "b d"
    # On the screen ``b`` is alone, so what is added below it gets a row.
    more = placed(left, "bd", "x", {"after": "b"})
    assert seen(shown(more, "bdx")) == "b x d"
    assert seen(shown(more, "abcdx")) == "a [b|c] x d"
    # The last one on the screen is the last, whatever was below it.
    assert seen(shown(placed(rows, "abc", "x", {"after": "c"}), "abcx")) == "a [b|c] x"


def test_nothing_given_is_changed():
    rows = [strip("ax", "b"), block("a"), strip("c", shares=[1])]
    before = copy.deepcopy(rows)
    first = placed(shown(rows, "abcd"), "abcd", "e", {"after": "a"})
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
        nu.run(Placed([], ["a", "b"], [], {"rows": wrong}))


def test_the_same_in_a_term():
    rows = [strip("a", "b", "c", shares=[0.3333, 0.3333, 0.3333])]
    assert problem(rows) == ""
    assert nu.run(Placed([], ["a", "b", "c", "d"], [], {"rows": rows}))[0] == [*rows, block("d")]
    assert nu.run(Shown(rows, ["c"]))[0] == [block("c")]
    assert nu.run(Placed(rows, ["a", "b", "c"], ["x"], {"before": "a"}))[0] == [block("x"), *rows]


def test_a_browser_may_say_all_rows_with_the_new_one_in_them():
    rows = [block("a"), strip("b", "c")]
    wanted = [strip("a", "x"), strip("b", "c")]
    assert placed(rows, "abc", "x", {"rows": wanted}) == wanted
    # One that came meanwhile is last, and what is no longer there is left out.
    assert seen(placed(rows, "abd", "x", {"rows": wanted})) == "[a|x] b d"
    with pytest.raises(ValueError, match="row"):
        placed(rows, "abc", "x", {"rows": [{"kind": "x"}]})


def test_one_that_is_there_already_is_put_elsewhere_and_not_twice():
    rows = [block("a"), strip("bc", "d"), block("e")]
    assert seen(placed(rows, "abcde", "a", {"after": "b"})) == "[bac|d] e"
    assert seen(placed(rows, "abcde", "de", {"before": "a"})) == "d e a [bc]"


def test_what_is_in_another_cell_has_no_place():
    rows = [block("a"), strip("b", "c"), block("d")]
    assert seen(without(rows, "ab")) == "c d"
    assert without(rows, "x") == rows
    assert nu.run(Without(rows, ["a", "b", "c"]))[0] == [block("d")]
    assert held([*rows, {"kind": "x"}, block("a")]) == ["a", "b", "c", "d"]


def test_rows_spelled_with_names_get_the_ids_they_stand_for():
    rows = [
        block("title"),
        {
            **strip("x", "y"),
            "columns": [
                {"blocks": ["chart"], "share": 0.5},
                {"blocks": ["table", "note"], "share": 0.5},
            ],
        },
    ]
    ids = {"title": "a", "chart": "b", "table": "c"}
    assert held(named(rows, ids)) == ["a", "b", "c", "note"]
    assert named(rows, {}) == rows
    assert named("nope", ids) == "nope"
    assert nu.run(Named([block("a")], {"a": "z"}))[0] == [block("z")]


def test_blocks_are_laid_out_by_the_width_in_the_order_they_are_read():
    rows = [strip("a", "b"), block("c"), block("d"), block("e")]
    steps = [[720, 3], [0, 1]]
    alone, wide = [block(id) for id in "abcde"], [strip("a", "b", "c"), strip("d", "e")]
    assert reflowed(rows, 1200, steps) == reflowed(rows, 720, steps) == wide
    assert reflowed(rows, 719, steps) == alone
    # No step is reached. Laid out already. And one that comes last.
    assert reflowed(rows, 1200, [[2000, 3]]) == alone
    assert reflowed(wide, 1200, steps) == wide
    assert seen(reflowed([*wide, block("f")], 1200, steps)) == "[a|b|c] [d|e|f]"
    assert reflowed([], 1200, steps) == []
    assert nu.run(Reflowed([block("a"), block("b")], 900, steps))[0] == [strip("a", "b")]


def applied(there, said):
    """What a browser that has ``there`` makes of these changes."""
    there = list(there)
    for change in said:
        ids = change.get("remove", change.get("insert"))
        there = [id for id in there if id not in ids]
        if "insert" in change:
            at = there.index(change["after"]) + 1 if change["after"] else 0
            there[at:at] = ids
    return there


def test_a_list_becomes_another_by_the_fewest_changes():
    assert changes([], []) == changes(["a", "b"], ["a", "b"]) == []
    assert changes([], ["a", "b"]) == [{"insert": ["a", "b"], "after": ""}]
    assert changes(list("abc"), list("abcd")) == [{"insert": ["d"], "after": "c"}]
    assert changes(list("abc"), list("ac")) == [{"remove": ["b"]}]
    assert changes(list("abcde"), list("bcdae")) == [{"insert": ["a"], "after": "d"}]
    assert changes(list("abcde"), list("eabcd")) == [{"insert": ["e"], "after": ""}]
    some = random.Random(7)  # noqa: S311
    for _ in range(300):
        one, other = (some.sample("abcdefgh", some.randrange(9)) for _ in range(2))
        assert applied(one, changes(one, other)) == other


def test_a_list_holds_what_it_loaded_whatever_comes_and_goes():
    def hold(order, held, size=0, gap=2):
        return "".join(holding(order, held, size, gap))

    assert hold("abcdef", "", 3) == "abc"
    assert hold("abc", "", 5) == "abc"
    # What comes at the near end, however much, and among them.
    assert hold("xyzwabcdef", "abc") == "xyzwabc"
    assert hold("axbcdef", "abc") == "axbc"
    # What goes at the far end, or moves up from there.
    assert hold("abdef", "abc") == "ab"
    assert hold("cabdef", "abc") == "cab"
    # One that moved far away doesn't bring all between.
    assert hold("bcdefga", "abc") == "bc"
    # Room was made.
    assert hold("abcxdef", "abc", 4) == "abcx"


def test_the_block_next_to_one_that_is_gone_takes_its_place():
    assert around("abcde", "c") == ["b", "d", "a", "e"]
    assert around("abc", "a") == ["b", "c"]
    assert around("abc", "x") == ["a", "b", "c"]


def test_the_rules_are_terms_too():
    rows = [block("a"), strip("b", "c")]
    assert nu.run(Held(rows))[0] == ["a", "b", "c"]
    assert nu.run(Problem(rows))[0] == ""
    assert "no row" in nu.run(Problem([{"kind": "x"}]))[0]
