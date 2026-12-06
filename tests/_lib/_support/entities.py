"""Entity kinds for the entity and search tests. A module of its own so a worker can import it.

``Note`` is an Entity asking three things, one per search input; ``Plain``
is a BaseEntity: read, drawn and said in a line, never added to by hand.
"""

from __future__ import annotations

import nu
import nuspace
import nustd.kv
import nustd.ui
from nu.lang import NULL
from nu.lang.sentinels import UNSET, Unset
from nuspace.entity import NUMBER_INPUT, SWITCH_INPUT, TEXT_INPUT, SearchField, entries


class Shown(nustd.ui.Column):
    """How a note draws."""

    body = nustd.ui.TextRef.slot()


class Asked(nustd.ui.Column):
    """A note's form."""

    body = nustd.ui.InputRef.slot()


class Note(nuspace.Entity, name="testing.Note"):
    body = nustd.kv.StrRef.slot()
    stars = nustd.kv.FloatRef.slot()
    done = nustd.kv.BoolRef.slot()

    @classmethod
    def match(
        cls,
        item: Note,
        *,
        text: nu.StrArg | Unset = UNSET,
        min_stars: nu.FloatArg | Unset = UNSET,
        done: nu.BoolArg | Unset = UNSET,
    ) -> nu.Bool:
        checks: list[nu.Nu] = []
        if text is not UNSET:
            body = nu.Str(item.body.fallback("")).lower()
            checks.append(body.contains(nu.Str(text).lower()))
        if min_stars is not UNSET:
            checks.append(nu.Float(item.stars.fallback(0.0)) >= min_stars)
        if done is not UNSET:
            checks.append(nu.Bool(item.done.fallback(False)) == done)
        return nu.And(*checks) if checks else nu.Bool(True)

    @classmethod
    def search_fields(cls) -> list[SearchField]:
        return [
            SearchField("text", TEXT_INPUT, "Text"),
            SearchField("min_stars", NUMBER_INPUT, "Min stars"),
            SearchField("done", SWITCH_INPUT, "Done"),
        ]

    @classmethod
    def repr(cls, item: Note) -> nu.Str:
        return nu.Str(item.body.fallback(""))

    @classmethod
    def render(cls, item: Note) -> nu.Nu:
        return Shown.body.set(item.body)

    @classmethod
    def render_form(cls, item: Note = NULL) -> nu.Nu:
        return Asked.body.set(nu.Str(item.body.fallback("")) if item is not NULL else "")


class Plain(nuspace.BaseEntity, name="testing.Plain"):
    body = nustd.kv.StrRef.slot()

    @classmethod
    def repr(cls, item: Plain) -> nu.Str:
        return nu.Str("plain: ") + nu.Str(item.body.fallback(""))

    @classmethod
    def render(cls, item: Plain) -> nu.Nu:
        return Shown.body.set(item.body)


def write(kind: type[nuspace.BaseEntity], node: str, key: str, **fields: object) -> nu.Nu:
    """One item's fields set at ``node``, slot by slot, as a program keeping it would. One commit."""
    at = entries(kind, node)[key]
    writes = nu.Sequential(*[getattr(at, k).set(v) for k, v in fields.items()])
    return nustd.kv.atomic(writes)
