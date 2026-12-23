"""Paths: what text parses to, and what is refused."""

from __future__ import annotations

import pytest

from nuspace.lang.path import UP, Path, parse_path


@pytest.mark.parametrize(
    ("text", "absolute", "steps"),
    [
        ("/", True, ()),
        ("/team/ideas", True, ("team", "ideas")),
        ("draft", False, ("draft",)),
        ("../ideas", False, (UP, "ideas")),
        (".", False, ()),
        ("..", False, (UP,)),
        ("../..", False, (UP, UP)),
        ("foo/..", False, ("foo", UP)),
        ("/..", True, (UP,)),
        ("/.", True, ()),
        ("./a/./b", False, ("a", "b")),
        ("my-notes_2/7", False, ("my-notes_2", "7")),
    ],
)
def test_parses(text, absolute, steps):
    assert parse_path(text) == Path(absolute, steps)


@pytest.mark.parametrize(
    ("text", "pos", "why"),
    [
        ("", 0, "a step is missing"),
        ("//", 1, "a step is missing"),
        ("/team/", 6, "a step is missing"),
        ("a//b", 2, "a step is missing"),
        ("...", 0, "'.' can't be in a name"),
        ("notes.md", 5, "'.' can't be in a name"),
        ("a/my notes", 4, "' ' can't be in a name"),
        (" a", 0, "' ' can't be in a name"),
        ("@h1", 0, "'@' can't be in a name"),
        ("/team/é", 6, "'é' can't be in a name"),
        ("a\n", 1, r"'\n' can't be in a name"),
    ],
)
def test_refuses(text, pos, why):
    with pytest.raises(ValueError) as refused:
        parse_path(text)
    assert str(refused.value) == f"path {text!r}, position {pos}: {why}"
