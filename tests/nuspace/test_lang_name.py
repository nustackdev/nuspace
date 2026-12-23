"""Generated slugs: their shape and the word lists."""

from __future__ import annotations

import re

import pytest

import nu
from nuspace.lang.name import ADJECTIVES, BASE57, NOUNS, generated_name
from nuspace.lang.slug import is_slug


#: ``adjective-noun-xxxxxx``, the tail base57: no 0, I, O, l, o.
SHAPE = re.compile(r"[a-z]+-[a-z]+-[1-9A-HJ-NP-Za-km-z]{6}")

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
        assert is_slug(name)


def test_generated_names_vary():
    assert len({mint() for _ in range(50)}) > 45


@pytest.mark.parametrize("words", [ADJECTIVES, NOUNS], ids=["adjectives", "nouns"])
def test_word_lists_are_slug_safe_unique_and_about_1k(words):
    assert len(set(words)) == len(words)
    assert all(re.fullmatch(r"[a-z]{3,8}", w) for w in words)
    assert 900 <= len(words) <= 1200


def test_no_adjective_is_a_color():
    assert not COLORS & set(ADJECTIVES)


def test_the_tail_alphabet_has_no_look_alikes():
    assert len(set(BASE57)) == 57
    assert not set("0IOlo") & set(BASE57)
