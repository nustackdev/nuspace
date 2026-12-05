"""Generated names: their shape, the word lists, the tail's color, a free one in a plane."""

from __future__ import annotations

import re

import pytest

import nu
import nuspace
import nuspace.ops.node
from nuspace.errors import Exists
from nuspace.ops.node import free_name
from nuspace.shapes import ROOT
from nuspace.utils.checks import name_spelled
from nuspace.utils.names import ADJECTIVES, NAME_TRIES, NOUNS, color_of, generated_name


SHAPE = re.compile(r"[a-z]+-[a-z]+-[0-9A-Za-z]{4}")

#: Words that name a color: never an adjective, the tail is the color.
COLORS = frozenset(
    """
    red blue green yellow orange purple violet pink brown black white grey gray gold golden
    silver silvery bronze copper amber azure beige coral crimson cyan indigo ivory jade lilac
    lime magenta maroon mauve navy ochre olive peach plum rose rosy ruby rusty russet scarlet
    sepia teal emerald sapphire cobalt auburn blonde ebony khaki lavender mint fawn cream
    creamy chestnut cherry lemon tawny inky saffron sage pearl pearly hazel dusky milky
    pewter topaz gilded smoky pale dark light verdant turquoise cerulean charcoal slate
    """.split()
)


def mint() -> str:
    return nu.run(generated_name())[0]


def test_a_generated_name_is_adjective_noun_tail_and_spelled_right():
    for _ in range(50):
        name = mint()
        assert SHAPE.fullmatch(name), name
        adjective, noun, _tail = name.split("-")
        assert adjective in ADJECTIVES
        assert noun in NOUNS
        name_spelled(name)  # raises Refused when spelled wrong


def test_generated_names_vary():
    assert len({mint() for _ in range(50)}) > 45


@pytest.mark.parametrize("words", [ADJECTIVES, NOUNS], ids=["adjectives", "nouns"])
def test_word_lists_are_slug_safe_unique_and_about_1k(words):
    assert len(set(words)) == len(words)
    assert all(re.fullmatch(r"[a-z]{3,8}", w) for w in words)
    assert 900 <= len(words) <= 1200


def test_no_adjective_is_a_color():
    assert not COLORS & set(ADJECTIVES)


def test_color_of_decodes_the_tail():
    assert color_of("a-b-0000") == "#000000"
    assert color_of("a-b-zzzz") == "#ffffff"
    name = mint()
    assert color_of(name) == color_of(name)
    assert re.fullmatch(r"#[0-9a-f]{6}", color_of(name))
    assert color_of("a-b-0001") != color_of("a-b-0002")
    with pytest.raises(ValueError, match="tail"):
        color_of("a-b-zz!z")


async def test_free_name_generates_one_free_in_the_plane(store):
    name = await store.read(nuspace.atomic(free_name(ROOT)))
    assert SHAPE.fullmatch(name)


async def test_free_name_gives_up_after_the_cap_when_every_try_is_taken(store, monkeypatch):
    taken = "quiet-breeze-k3Xa"
    await store.run(nuspace.atomic(nuspace.plane.add(ROOT, "s", name=taken)))
    monkeypatch.setattr(nuspace.ops.node, "generated_name", lambda: nu.Str(taken))
    with pytest.raises(Exists, match=f"after {NAME_TRIES} tries"):
        await store.read(nuspace.atomic(free_name(ROOT)))
