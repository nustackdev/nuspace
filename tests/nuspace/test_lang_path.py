"""Paths: what text parses to, and what is refused."""

from __future__ import annotations

import re

import pytest
from cell_model import seeded, smallest

from nuspace.lang import UP, Path, parse_path


#: The grammar of the spec, as one pattern.
STEP = r"(?:\.\.|\.|[A-Za-z0-9_-]+)"
GRAMMAR = re.compile(rf"/|/?{STEP}(?:/{STEP})*")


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
        ("/..", True, (UP,)),
        ("my-notes_2/7", False, ("my-notes_2", "7")),
        ("-/_/0", False, ("-", "_", "0")),
        ("a/a/a", False, ("a", "a", "a")),
    ],
)
def test_parses(text, absolute, steps):
    assert parse_path(text) == Path(absolute, steps)


@pytest.mark.parametrize(
    ("text", "same"), [("/.", "/"), ("./a/./b/.", "a/b"), ("./..", ".."), ("././.", ".")]
)
def test_a_dot_goes_nowhere_and_is_left_out(text, same):
    assert parse_path(text) == parse_path(same)


@pytest.mark.parametrize(
    ("text", "steps"), [("foo/..", ("foo", UP)), ("/a/../a", ("a", UP, "a")), ("a/./..", ("a", UP))]
)
def test_every_step_down_and_up_is_kept(text, steps):
    assert parse_path(text).steps == steps


@pytest.mark.parametrize(
    ("text", "pos", "why"),
    [
        ("", 0, "a step is missing"),
        ("//", 1, "a step is missing"),
        ("//a", 1, "a step is missing"),
        ("/team/", 6, "a step is missing"),
        ("../", 3, "a step is missing"),
        ("a//b", 2, "a step is missing"),
        ("...", 0, "'.' can't be in a name"),
        (".a", 0, "'.' can't be in a name"),
        ("..a", 0, "'.' can't be in a name"),
        ("a..", 1, "'.' can't be in a name"),
        ("notes.md", 5, "'.' can't be in a name"),
        ("/a/notes.md/b", 8, "'.' can't be in a name"),
        ("a/my notes", 4, "' ' can't be in a name"),
        (" a", 0, "' ' can't be in a name"),
        ("a/ b", 2, "' ' can't be in a name"),
        ("/ ", 1, "' ' can't be in a name"),
        ("@h1", 0, "'@' can't be in a name"),
        ("#h1", 0, "'#' can't be in a name"),
        ("*", 0, "'*' can't be in a name"),
        ("a\\b", 1, r"'\\' can't be in a name"),
        ("/team/é", 6, "'é' can't be in a name"),
        ("caf\u0065\u0301", 4, "'\u0301' can't be in a name"),
        ("a\n", 1, r"'\n' can't be in a name"),
        ("bad one/bad two", 3, "' ' can't be in a name"),
    ],
)
def test_refuses(text, pos, why):
    with pytest.raises(ValueError) as refused:
        parse_path(text)
    assert str(refused.value) == f"path {text!r}, position {pos}: {why}"


def test_equal_paths_are_one_key_and_none_can_be_changed():
    assert parse_path("a/./b") == Path(False, ("a", "b")) != parse_path("/a/b")
    assert len({parse_path("a/./b"), parse_path("a/b"), Path(False, ("a", "b"))}) == 1
    with pytest.raises(AttributeError):
        parse_path("a/b").steps = ()


def test_a_text_is_parsed_once_and_refused_every_time():
    assert parse_path("a/parsed/once") is parse_path("a/parsed/once")
    for _ in range(2):
        with pytest.raises(ValueError, match="position 1"):
            parse_path("a b")


def test_a_path_may_be_very_long():
    assert parse_path("/" + "/".join(["a", ".."] * 50_000)).steps == ("a", UP) * 50_000


def test_random_text_parses_exactly_when_the_grammar_allows_it():
    seed = 1
    rng = seeded(seed)

    def wrong(text):
        """What is wrong with how ``text`` is taken, or ``None``."""
        try:
            path = parse_path(text)
        except ValueError as refused:
            said = re.match(rf"path {re.escape(repr(text))}, position (\d+): .", str(refused))
            if not (said and int(said[1]) <= len(text)):
                return f"a bad message: {refused}"
            return "refused" if GRAMMAR.fullmatch(text) else None
        if not GRAMMAR.fullmatch(text):
            return "accepted"
        steps = tuple(step for step in text.split("/") if step not in ("", "."))
        return None if path == Path(text[0] == "/", steps) else f"parsed as {path}"

    parsed = 0
    for _ in range(20_000):
        text = "".join(rng.choice(["/", "/", ".", "..", "a", "b-1", " ", "é"]) for _ in range(6))
        text = text[: rng.randrange(9)]
        parsed += GRAMMAR.fullmatch(text) is not None
        if wrong(text):
            text = smallest(text, wrong)
            pytest.fail(f"seed {seed}, path {text!r}: {wrong(text)}")
    assert 2_000 < parsed < 18_000
