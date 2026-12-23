"""Selectors: what text parses to, and what is refused."""

from __future__ import annotations

import pytest

from nuspace.lang.selector import Attribute, Class, Id, Name, Part, Selector, parse_selector


WEB = Part((Class("web"),))
BOARD = Part((Class("board"),))


@pytest.mark.parametrize(
    ("text", "parts"),
    [
        (".web", [WEB]),
        ("> .web", [Part((Class("web"),), direct=True)]),
        ("> *", [Part((), direct=True)]),
        ("*", [Part(())]),
        ("#h1", [Part((Id("h1"),))]),
        (".board > status", [BOARD, Part((Name("status"),), direct=True)]),
        (".board>status", [BOARD, Part((Name("status"),), direct=True)]),
        (" .board \n .web ", [BOARD, WEB]),
        ("draft.web[icon=bot]", [Part((Name("draft"), Class("web"), Attribute("icon", "bot")))]),
        ("[icon]", [Part((Attribute("icon"),))]),
        ('[icon=""]', [Part((Attribute("icon", ""),))]),
        ('[ title = "Notes v1.2" ]', [Part((Attribute("title", "Notes v1.2"),))]),
        (r'[t="a \"b\" \\ > :c]"]', [Part((Attribute("t", r'a "b" \ > :c]'),))]),
        ("a > * .web", [Part((Name("a"),)), Part((), direct=True), WEB]),
    ],
)
def test_parses(text, parts):
    assert parse_selector(text) == Selector(tuple(parts))


@pytest.mark.parametrize(
    ("text", "pos", "why"),
    [
        ("", 0, "expected a name"),
        (">", 1, "expected a name"),
        (".board >", 8, "expected a name"),
        ("a > > b", 4, "expected a name"),
        (". web", 1, "expected a class"),
        ("#", 1, "expected an id"),
        ("[]", 1, "expected an attribute"),
        ("[name=draft]", 1, "no attribute is called 'name', write x"),
        ("[ id ]", 2, "no attribute is called 'id', write #x"),
        ("a[class=web]", 2, "no attribute is called 'class', write .x"),
        ("[icon=]", 6, "expected a value"),
        ("[icon", 5, "expected ']'"),
        ("[title=Notes v1]", 13, "expected ']'"),
        ("draft*", 5, "unexpected '*'"),
        (".web, .board", 4, "unexpected ','"),
        (r'[t="a\n"]', 5, "are escapes"),
        ('[t="a', 3, "the quote is never closed"),
        (".web:open", 4, "':' is reserved"),
    ],
)
def test_refuses(text, pos, why):
    with pytest.raises(ValueError) as refused:
        parse_selector(text)
    message = str(refused.value)
    assert message.startswith(f"selector {text!r}, position {pos}: ")
    assert why in message
