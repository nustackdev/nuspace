"""What the menus say of the body of a Recipe: its docstring and its arguments, whatever they are."""

from __future__ import annotations

import functools

import pytest

import nu
from nu.lang import UNSET, Unset
from nuspace.web.signature import args, docs


class Fails:
    def __repr__(self):
        raise ValueError("no repr")


class Closed:
    """One that says nothing of itself."""

    @property
    def __signature__(self):
        raise ValueError("no signature")

    @property
    def __doc__(self):
        raise ValueError("no docs")

    def __call__(self):
        return nu.Noop()


def said(body):
    return {arg.pop("name"): tuple(arg.values()) for arg in args(body)}


def test_types_and_defaults_read_as_a_person_writes_them():
    def body(
        source: nu.StrArg,
        *,
        label: nu.StrArg = "",
        rows: nu.ListArg[dict[str, object]] = ({},),
        width: nu.FloatArg | nu.NoneArg = None,
        target: nu.StrArg | Unset = UNSET,
        bare=1,
        **more: object,
    ):
        """First.

        Second, ``code``.
        """

    assert said(body) == {
        "source": ("str", None, True),
        "label": ("str", "''", False),
        "rows": ("list[dict[str, object]]", "({},)", False),
        "width": ("float | None", "None", False),
        "target": ("str", None, False),
        "bare": ("", "1", False),
    }
    assert docs(body) == "First.\n\nSecond, ``code``."


def test_aliases_that_were_evaluated_read_the_same():
    def body(count, names): ...

    body.__annotations__ = {"count": nu.IntArg, "names": nu.ListArg[str]}
    assert said(body) == {"count": ("int", None, True), "names": ("list[str]", None, True)}


def test_a_default_is_short_or_none_at_all():
    def body(table=[{"key": "k" * 50}] * 100_000, text="x" * 1000, fails=Fails(), it=object()):  # noqa: B008
        ...

    found = said(body)
    assert found["table"][1].startswith("[{'key': 'kkk")
    assert all(len(found[name][1]) <= 80 for name in ("table", "text"))
    assert found["fails"] == found["it"] == ("", None, False)


@pytest.mark.parametrize("body", [Closed(), dict, lambda: nu.Noop()])
def test_a_body_that_says_nothing_has_no_arguments(body):
    assert args(body) == []


def test_docs_are_of_the_body_alone():
    assert docs(Closed()) == docs(lambda: nu.Noop()) == ""
    assert docs(functools.partial(lambda a: a, 1)) == ""
