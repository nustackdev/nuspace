"""Selectors: what text parses to, and what is refused."""

from __future__ import annotations

import re

import pytest
from cell_model import BLANK, random_parts, seeded, smallest, spell

from nuspace.lang.selector import Has, Part, Selector, parse_selector


ANY = Part(())
WEB = Part((Has("class", "web"),))
BOARD = Part((Has("class", "board"),))
STATUS = Part((Has("name", "status"),), direct=True)

#: The grammar of the spec, as one pattern.
_S, _SLUG = f"[{BLANK}]*", "[A-Za-z0-9_-]+"
_VALUE = rf'(?:"(?:[^"\\]|\\["\\])*"|(?!["{BLANK}])[^\]]*[^\]"{BLANK}])'
_TEST = rf"(?:[#.]{_SLUG}|\[{_S}{_SLUG}{_S}(?:={_S}{_VALUE}{_S})?\])"
_PART = rf"(?:(?:{_SLUG}|\*){_TEST}*|{_TEST}+)"
GRAMMAR = re.compile(rf"{_S}(?:>{_S})?{_PART}(?:(?:{_S}>{_S}|[{BLANK}]+){_PART})*{_S}")


def value(text):
    """The one value in a selector like ``[a=b]``."""
    ((test,),) = (part.tests for part in parse_selector(text).parts)
    return test.value


@pytest.mark.parametrize(
    ("text", "parts"),
    [
        (".web", [WEB]),
        ("*", [ANY]),
        ("#h1", [Part((Has("id", "h1"),))]),
        ("draft", [Part((Has("name", "draft"),))]),
        ("[icon]", [Part((Has("icon"),))]),
        ("[icon=bot]", [Part((Has("icon", "bot"),))]),
        ("> .web", [Part(WEB.tests, direct=True)]),
        ("> *", [Part((), direct=True)]),
        (".board .web", [BOARD, WEB]),
        (".board > status", [BOARD, STATUS]),
        ("a > * .web", [Part((Has("name", "a"),)), Part((), direct=True), WEB]),
        ("* * > *", [ANY, ANY, Part((), direct=True)]),
        (
            "draft.web[icon=bot]",
            [Part((Has("name", "draft"), Has("class", "web"), Has("icon", "bot")))],
        ),
        ("[icon]#h1.web", [Part((Has("icon"), Has("id", "h1"), Has("class", "web")))]),
        (".a.a", [Part((Has("class", "a"), Has("class", "a")))]),
        ("1.5", [Part((Has("name", "1"), Has("class", "5")))]),
        ("-_-", [Part((Has("name", "-_-"),))]),
    ],
)
def test_parses(text, parts):
    assert parse_selector(text) == Selector(tuple(parts))


@pytest.mark.parametrize(
    ("text", "same"),
    [
        (" .board \n .web ", ".board .web"),
        (".board>status", ".board > status"),
        (".board\t>\r\n\f status", ".board > status"),
        ("  >  .web  ", ">.web"),
        ("[ icon ]", "[icon]"),
        ("[\ticon\n=\f bot\r]", "[icon=bot]"),
        ('[icon= "bot" ]', "[icon=bot]"),
    ],
)
def test_whitespace_is_free_around_joins_inside_brackets_and_at_both_ends(text, same):
    assert parse_selector(text) == parse_selector(same)


@pytest.mark.parametrize(
    ("text", "tests"),
    [
        ("a.b", (Has("name", "a"), Has("class", "b"))),
        ("*.b", (Has("class", "b"),)),
        ("[a].b", (Has("a"), Has("class", "b"))),
    ],
)
def test_tests_written_together_are_one_part_and_apart_are_two(text, tests):
    assert parse_selector(text).parts == (Part(tests),)
    assert len(parse_selector(text.replace(".b", " .b")).parts) == 2


@pytest.mark.parametrize("test", ["#h1", ".web", "[icon]", "#h1.web[icon=bot]"])
def test_a_star_before_other_tests_adds_nothing(test):
    assert parse_selector("*" + test) == parse_selector(test)


@pytest.mark.parametrize(
    ("text", "want"),
    [
        ("[icon]", None),
        ("[price=1.5]", "1.5"),
        ("[icon=lucide:bot]", "lucide:bot"),
        ("[icon=:bot]", ":bot"),
        ("[ title =  hello there ]", "hello there"),
        ("[name = a \t b]", "a \t b"),
        ('[t=5" > x \\ y]', '5" > x \\ y'),
        ("[a==b]", "=b"),
        ("[a='b']", "'b'"),
        ("[a=[b]", "[b"),
        ("[a=\\]", "\\"),
        ("[a=é ☃]", "é ☃"),
        ("[a=\u00a0b\u00a0]", "\u00a0b\u00a0"),
    ],
)
def test_a_value_with_no_quotes_goes_up_to_the_bracket(text, want):
    assert value(text) == want


@pytest.mark.parametrize(
    ("text", "want"),
    [
        ('[icon=""]', ""),
        ('[icon="bot"]', "bot"),
        ('[ title = " Notes v1.2" ]', " Notes v1.2"),
        ('[t="\n"]', "\n"),
        (r'[t="a \"b\" \\ > :c]"]', r'a "b" \ > :c]'),
        (r'[t="\\"]', "\\"),
        (r'[t="\""]', '"'),
        (r'[t="\\\""]', r"\""),
        (r'[t="\\n"]', r"\n"),
        ('[t="é ☃"]', "é ☃"),
    ],
)
def test_quotes_hold_any_text_with_two_escapes(text, want):
    assert value(text) == want


@pytest.mark.parametrize(
    ("short", "long"),
    [
        ("draft", "[name=draft]"),
        ("#h1", "[id=h1]"),
        (".web", "[class=web]"),
        (".web", '[ class = "web" ]'),
        ("draft#h1.web", "[name=draft][id=h1][class=web]"),
        ("a > .b", "[name=a] > [class=b]"),
    ],
)
def test_the_short_forms_are_the_same_tests(short, long):
    assert parse_selector(short) == parse_selector(long)


PART = "expected a name, '*', '#', '.' or '['"
RESERVED = "':' is reserved for tests other layers add"
CLOSE = "expected ']'"


@pytest.mark.parametrize(
    ("text", "pos", "why"),
    [
        # a part is missing, or starts with something else
        ("", 0, PART),
        (" \n", 2, PART),
        (">", 1, PART),
        ("> ", 2, PART),
        (".board >", 8, PART),
        ("a > > b", 4, PART),
        ("a >> b", 3, PART),
        ("a ]", 2, PART),
        ('"a"', 0, PART),
        ("é", 0, PART),
        ("\u00a0a", 0, PART),
        # a slug is missing
        (". web", 1, "expected a class"),
        ("a..b", 2, "expected a class"),
        (".é", 1, "expected a class"),
        ("#", 1, "expected an id"),
        ("# h1", 1, "expected an id"),
        ("[]", 1, "expected an attribute"),
        ("[ =a]", 2, "expected an attribute"),
        ("[*]", 1, "expected an attribute"),
        # parts are joined by whitespace or >
        ("draft*", 5, "unexpected '*'"),
        ("*draft", 1, "unexpected 'd'"),
        ("[a]b", 3, "unexpected 'b'"),
        (".web, .board", 4, "unexpected ','"),
        ("a+b", 1, "unexpected '+'"),
        ("a/b", 1, "unexpected '/'"),
        ("a\u00a0b", 1, r"unexpected '\xa0'"),
        ("a\vb", 1, r"unexpected '\x0b'"),
        ("[a=b]]", 5, "unexpected ']'"),
        # brackets and values
        ("[icon", 5, CLOSE),
        ("[icon ", 6, CLOSE),
        ("[icon=", 6, CLOSE),
        ("[icon=bot", 9, CLOSE),
        ("[a b=c]", 3, CLOSE),
        ("[a!=b]", 2, CLOSE),
        ('[title="Notes" v1]', 15, CLOSE),
        ('[t="a"', 6, CLOSE),
        ("[icon=]", 6, 'expected a value, write "" for an empty one'),
        ("[icon= ]", 7, 'expected a value, write "" for an empty one'),
        ('[icon=a bot"]', 6, "a value that ends with a quote goes between quotes"),
        ('[icon= bot" ]', 7, "a value that ends with a quote goes between quotes"),
        ('[icon=:bot"]', 6, "a value that ends with a quote goes between quotes"),
        ('[t="a', 3, "the quote is never closed"),
        ('[t= "a]', 4, "the quote is never closed"),
        (r'[t="a\n"]', 5, r"only \" and \\ are escapes"),
        ('[t="a\\', 5, r"only \" and \\ are escapes"),
        # kept for later
        (":open", 0, RESERVED),
        (".web:open", 4, RESERVED),
        (".web :open", 5, RESERVED),
        ("a > :open", 4, RESERVED),
        ("[a]:open", 3, RESERVED),
        ("[:open]", 1, RESERVED),
        ("[icon:open]", 5, RESERVED),
    ],
)
def test_refuses(text, pos, why):
    with pytest.raises(ValueError) as refused:
        parse_selector(text)
    assert str(refused.value) == f"selector {text!r}, position {pos}: {why}"


def test_equal_selectors_are_one_key_and_none_can_be_changed():
    assert parse_selector("a > b") != parse_selector("a b") != parse_selector("b a")
    assert parse_selector("[a]") != parse_selector('[a=""]') != parse_selector("[a=None]")
    assert len({parse_selector(text) for text in ("a>b", "a > b", "[name=a] >b")}) == 1
    with pytest.raises(AttributeError):
        parse_selector("a").parts = ()


def test_a_text_is_parsed_once_and_refused_every_time():
    assert parse_selector("parsed > once") is parse_selector("parsed > once")
    for _ in range(2):
        with pytest.raises(ValueError, match="position 1"):
            parse_selector("a,b")


def test_a_selector_may_be_very_long():
    assert parse_selector("a > " * 20_000 + "b").parts[-1] == Part((Has("name", "b"),), direct=True)
    assert len(parse_selector(".a" * 20_000).parts[0].tests) == 20_000
    assert value(f'[a="{chr(92) * 2 * 50_000}"]') == "\\" * 50_000


def test_a_random_selector_parses_to_what_it_was_written_from():
    seed = 2
    rng = seeded(seed)

    def text():
        return "".join(rng.choice('ab1 \t\n"\\][=>.#:*é☃\u00a0') for _ in range(rng.randrange(6)))

    for _ in range(5_000):
        parts = random_parts(rng, ("h1", "h-2"), values=text)
        written = spell(rng, parts)
        assert parse_selector(written) == Selector(parts), f"seed {seed}, {written!r}"


def test_random_text_parses_exactly_when_the_grammar_allows_it():
    seed = 3
    rng = seeded(seed)
    pieces = ["a", ".web", "#h1", "[a]", "[a=b]", '[a="b"]', " ", ">", "*", *'.#[]"\\=:, \n1é']

    def garbage():
        if rng.random() < 0.5:
            return "".join(rng.choice(pieces) for _ in range(rng.randrange(8)))
        text = spell(rng, random_parts(rng, ("h1",)))
        for _ in range(rng.choice((1, 1, 2, 3))):
            at = rng.randrange(len(text) + 1)
            text = text[:at] + rng.choice(["", *pieces]) + text[at + rng.randrange(2) :]
        return text

    def wrong(text):
        """What is wrong with how ``text`` is taken, or ``None``."""
        try:
            parts = parse_selector(text).parts
        except ValueError as refused:
            said = re.match(rf"selector {re.escape(repr(text))}, position (\d+): .", str(refused))
            if not (said and int(said[1]) <= len(text)):
                return f"a bad message: {refused}"
            return "refused" if GRAMMAR.fullmatch(text) else None
        if not GRAMMAR.fullmatch(text):
            return "accepted"
        again = parse_selector(spell(seeded(0), parts)).parts
        return None if again == parts else f"parsed as {parts}"

    parsed = 0
    for _ in range(10_000):
        text = garbage()
        parsed += GRAMMAR.fullmatch(text) is not None
        if wrong(text):
            text = smallest(text, wrong)
            pytest.fail(f"seed {seed}, selector {text!r}: {wrong(text)}")
    assert 1_000 < parsed < 9_000
