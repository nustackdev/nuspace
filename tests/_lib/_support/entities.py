"""Kinds of Entity for the Entity and search tests. A module of its own so a worker can import it.

``Note`` has every verb a consumer checks for, and its ``body`` is
searchable text; ``Plain`` has none, so every capability check fails on it
and a search refuses it.
"""

from __future__ import annotations

import nu
import nuspace
import nustd.kv
import nustd.ui
from nu.lang import UNSET, Unset


class Shown(nustd.ui.Column):
    """How a note draws in full."""

    body = nustd.ui.TextRef.slot()


class Note(nuspace.Entity, name="testing.Note"):
    body = nuspace.IndexedStrRef.slot()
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
    def render(cls, item: Note) -> nu.Nu:
        return Shown.body.set(item.body)

    @classmethod
    def form(cls, item: Note) -> nu.Nu:
        return nu.Noop()

    @classmethod
    def search_form(cls) -> nu.Nu:
        return nu.Noop()

    @classmethod
    def repr(cls, item: Note) -> nu.Nu:
        return nu.Dict.of(
            body=item.body.fallback(""),
            stars=item.stars.fallback(0.0),
            done=item.done.fallback(False),
        )

    @classmethod
    def str(cls, item: Note) -> nu.Str:
        return nu.Str(item.body.fallback(""))


class Plain(nuspace.Entity, name="testing.Plain"):
    body = nustd.kv.StrRef.slot()


class Film(nu.Shape):
    """Not an Entity: a Shape holding a Note embedded."""

    title = nustd.kv.StrRef.slot()
    review = nustd.kv.ShapeRef.slot(Note)


def write(kind: type[nuspace.Entity], node: str, key: str, **fields: object) -> nu.Nu:
    """One item's fields set at ``node``, as a program keeping it would. One commit."""
    at = nuspace.entity.collection(kind, node)[key]
    writes = nu.Sequential(*[getattr(at, k).set(v) for k, v in fields.items()])
    return nustd.kv.atomic(writes)
