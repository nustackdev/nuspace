"""The changes that keep an ordered list of ids in step with a browser: the fewest ids move."""

from __future__ import annotations

import random

from _support.session import applied

import nu
from nuspace.web.refs.lists import ListOps, list_ops


def run(sent: list[str], ids: list[str]) -> list[str]:
    held = list(sent)
    for op in list_ops(sent, ids):
        held = applied(held, op["op"], op)
    return held


def test_an_equal_list_sends_nothing():
    assert list_ops(["a", "b"], ["a", "b"]) == []


def test_a_rotation_sends_one_insert_of_the_moved_ids():
    assert list_ops(list("abcde"), list("cdeab")) == [
        {"op": "insert", "ids": ["a", "b"], "after": "e"}
    ]


def test_front_to_end_and_end_to_front_are_one_insert():
    assert list_ops(list("abcd"), list("bcda")) == [{"op": "insert", "ids": ["a"], "after": "d"}]
    assert list_ops(list("abcd"), list("dabc")) == [{"op": "insert", "ids": ["d"], "after": ""}]


def test_ids_entering_in_a_row_go_as_one_block_and_leaving_ids_one_remove():
    assert list_ops(["a", "x", "d"], ["a", "b", "c", "d"]) == [
        {"op": "remove", "ids": ["x"]},
        {"op": "insert", "ids": ["b", "c"], "after": "a"},
    ]


def test_applied_ops_always_reach_the_target():
    rnd = random.Random(7)  # noqa: S311 -- a fixed seed, not a secret
    pool = list("abcdefghijkl")
    for _ in range(2000):
        sent = rnd.sample(pool, rnd.randint(0, len(pool)))
        ids = rnd.sample(pool, rnd.randint(0, len(pool)))
        assert run(sent, ids) == ids


def test_the_term_yields_the_same_ops():
    got, _ = nu.run(ListOps(["a", "b"], ["b", "a"]))
    assert got == list_ops(["a", "b"], ["b", "a"])
