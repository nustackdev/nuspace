"""Slugs: the words that ids, names, classes and the names of attributes are."""

from __future__ import annotations

import string

import pytest

from nuspace.lang import is_attribute_name, is_slug, is_spec_id, is_spec_name


SLUGS = ["a", "A", "0", "-", "_", "my-notes_2", "__order__", "--", "None", "x" * 5000]

NOT_SLUGS = [
    "",
    " ",
    "a b",
    " a",
    "a ",
    "a\n",
    "\na",
    "a\x00",
    "notes.md",
    "a/b",
    "a:b",
    "é",
    "e\u0301",
    "٣",
    "²",
    "\uff41",
    "\u212a",
    "☃",
    None,
    5,
    True,
    b"a",
    ["a"],
    ("a",),
]


def test_only_ascii_letters_digits_dash_and_underscore_are_in_a_slug():
    allowed = {chr(n) for n in range(0x3000) if is_slug(chr(n))}
    assert allowed == {*string.ascii_letters, *string.digits, "-", "_"}


@pytest.mark.parametrize("text", SLUGS, ids=lambda text: text[:12])
def test_is_a_slug(text):
    assert is_slug(text) is True


@pytest.mark.parametrize("text", NOT_SLUGS, ids=ascii)
def test_is_no_slug(text):
    assert is_slug(text) is False
    assert is_attribute_name(text) is False


@pytest.mark.parametrize("name", ["id", "name", "class"])
def test_an_attribute_is_never_called_what_every_cell_has(name):
    assert is_slug(name)
    assert is_attribute_name(name) is False


@pytest.mark.parametrize("name", ["cls", "Id", "NAME", "class-", "names", "path", "-"])
def test_any_other_slug_names_an_attribute(name):
    assert is_attribute_name(name) is True


@pytest.mark.parametrize(
    ("text", "name", "id"),
    [
        ("simple", True, False),
        ("agentic.simple", True, True),
        ("A_1-x.b.c", True, True),
        ("", False, False),
        (".", False, False),
        ("a.", False, False),
        (".a", False, False),
        ("a..b", False, False),
        ("a b.c", False, False),
        ("a.b\n", False, False),
        (None, False, False),
        (1.5, False, False),
    ],
)
def test_the_name_of_a_spec_is_slugs_and_its_id_is_two_or_more(text, name, id):
    assert is_spec_name(text) is name
    assert is_spec_id(text) is id
