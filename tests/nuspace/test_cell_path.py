"""The parse layer: segments to normalized navigation items. Pure, no store."""

from __future__ import annotations

import pytest

from nuspace.cell.path import ById, Name, Root, Stay, Through, Up, parse, tokens


def test_a_string_splits_into_its_items():
    assert tokens(["/team/notes"]) == [Root(), Name("team"), Name("notes")]
    assert tokens(["../x/./y/"]) == [Up(), Name("x"), Stay(), Name("y")]
    assert tokens(["/"]) == [Root()]
    assert tokens(["~p_19a/notes"]) == [ById("p_19a"), Name("notes")]
    assert tokens(["/.init"]) == [Root(), Name(".init")]


def test_a_bare_tilde_takes_the_next_part_as_its_id():
    assert tokens(["~", "p_19a"]) == [ById("p_19a")]
    assert tokens(["~/p_19a/x"]) == [ById("p_19a"), Name("x")]


def test_a_list_of_ids_is_an_entry_anchor():
    assert tokens([["root", "p", "c"]]) == [Through("p", "c")]
    assert tokens([("p", "c")]) == [Through("p", "c")]
    assert tokens([["root"]]) == [Through("", "root")]


def test_parse_normalizes_to_an_anchor_then_ups_then_names():
    cases = {
        ("/",): (Root(),),
        ("/team/notes",): (Root(), Name("team"), Name("notes")),
        ("/team", "notes"): (Root(), Name("team"), Name("notes")),
        ("/", "baz", "foo/bar", "../"): (Root(), Name("baz"), Name("foo")),
        ("~p", "a/../b"): (ById("p"), Name("b")),
        ("~p", "./a/."): (ById("p"), Name("a")),
        ("~p", "../.."): (ById("p"), Up(), Up()),
        ("~p", "../x"): (ById("p"), Up(), Name("x")),
        ("~p", "x/../../y"): (ById("p"), Up(), Name("y")),
        ("/a/b", "../../.."): None,
    }
    for segments, items in cases.items():
        if items is None:
            with pytest.raises(ValueError, match="nothing above /"):
                parse(segments)
        else:
            assert parse(segments) == items, segments


def test_an_anchor_anywhere_resets():
    assert parse(["/a/b", "~q", "x"]) == (ById("q"), Name("x"))
    assert parse(["~q/x", "/y"]) == (Root(), Name("y"))
    assert parse([["root", "p", "c"], "../d"]) == (Through("p", "c"), Up(), Name("d"))
    assert parse([["root", "p", "c"], "/"]) == (Root(),)
    assert parse(["/a", ["p", "c"]]) == (Through("p", "c"),)


def test_parse_refuses_what_the_grammar_does_not_spell():
    for bad in (
        [""],
        ["a//b"],
        ["/a//b"],
        ["~"],
        ["~", "/x"],
        ["~", ".."],
        ["/.."],
        ["/a/../.."],
        [[]],
        [["p", ""]],
        [3],
    ):
        with pytest.raises(ValueError, match="cell path"):
            parse(bad)


def test_a_path_with_no_anchor_has_no_base():
    for relative in (["notes"], ["."], [".."], ["../x"]):
        with pytest.raises(ValueError, match="no anchor"):
            parse(relative)
