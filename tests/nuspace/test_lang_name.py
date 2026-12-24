"""Generated slugs: their shape and the word lists."""

from __future__ import annotations

import re

import pytest

import nu
from nuspace.lang import is_slug
from nuspace.lang.name import ADJECTIVES, BASE57, NOUNS, TAIL_LEN, generated_name


#: ``adjective-noun-xxxxxx``, the tail base57: no 0, I, O, l, o.
SHAPE = re.compile(r"([a-z]+)-([a-z]+)-([1-9A-HJ-NP-Za-kmnp-z]{6})")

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


@pytest.fixture(scope="module")
def names():
    """Three hundred of them, each a run of the same term."""
    program = nu.compile(generated_name())
    return [nu.eval(program, nu.Context())[0] for _ in range(300)]


def test_a_generated_name_is_a_slug(names):
    assert all(map(is_slug, names))


def test_a_generated_name_is_an_adjective_a_noun_and_a_tail(names):
    for name in names:
        adjective, noun, tail = SHAPE.fullmatch(name).groups()
        assert adjective in ADJECTIVES
        assert noun in NOUNS
        assert len(tail) == TAIL_LEN


def test_one_term_draws_another_name_on_every_run(names):
    assert len(set(names)) == len(names)


def test_every_part_of_a_name_is_drawn(names):
    adjectives, nouns, tails = zip(*(name.split("-") for name in names), strict=True)
    assert len(set(adjectives)) > 200
    assert len(set(nouns)) > 200
    assert set("".join(tails)) == set(BASE57)


@pytest.mark.parametrize("words", [ADJECTIVES, NOUNS], ids=["adjectives", "nouns"])
def test_word_lists_are_slug_safe_unique_and_about_1k(words):
    assert len(set(words)) == len(words)
    assert all(re.fullmatch(r"[a-z]{3,8}", w) for w in words)
    assert 900 <= len(words) <= 1200


def test_no_adjective_is_a_color():
    assert not COLORS & set(ADJECTIVES)


def test_the_tail_alphabet_has_no_look_alikes():
    assert len(set(BASE57)) == len(BASE57) == 57
    assert not set("0IOlo") & set(BASE57)
