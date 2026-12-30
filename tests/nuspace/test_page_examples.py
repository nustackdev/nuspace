"""The examples in the docstrings of ``nuspace.page`` run as they stand."""

from __future__ import annotations

import importlib
import inspect
import pkgutil
import re
import textwrap
import types

import pytest
from paged import drew, shown
from window import Window, until

import nu
import nuspace.page
from nuspace.page import Page
from nuspace.page.refs import here


#: What an example that is no whole module has around it.
AROUND = "import nu\nimport nustd.kv as kv\nfrom nucell_std.state import state\nfrom nuspace.page import *\n"

BLOCK = re.compile(r"::\n\n((?:(?: {4,}.*)?\n)+)")


def _documented():
    """Each docstring of the package by where it is."""
    names = [one.name for one in pkgutil.walk_packages(nuspace.page.__path__, "nuspace.page.")]
    for name in ("nuspace.page", *names):
        module = importlib.import_module(name)
        yield name, module
        for held in vars(module).values():
            if getattr(held, "__module__", None) != name:
                continue
            yield f"{name}.{held.__name__}", held
            if isinstance(held, type):
                for part, it in vars(held).items():
                    it = getattr(it, "__func__", it)
                    if isinstance(it, types.FunctionType):
                        yield f"{name}.{held.__name__}.{part}", it


def _examples():
    for where, held in _documented():
        doc = inspect.cleandoc(held.__doc__ or "") + "\n"
        for nr, found in enumerate(BLOCK.findall(doc)):
            yield pytest.param(textwrap.dedent(found), id=f"{where}-{nr}")


EXAMPLES = list(_examples())


def test_there_are_some():
    assert len(EXAMPLES) > 15


@pytest.mark.parametrize("source", EXAMPLES)
def test_an_example_runs(source):
    """It is evaluated, each kind of Page in it is built, and each function called."""
    book = type("Book", (Page, nuspace.page.arrangement.List), {"lazy": True})
    ref = here()
    names = {"ref": ref, "page": "p", "block": "b", "chart": "c", "notes": "n", "cls": book}
    given = {"Book": book, "__name__": "example", **names}
    whole = source.lstrip().startswith(("import ", "from "))
    if not whole:
        exec(AROUND, given)  # noqa: S102
    exec(source, given)  # noqa: S102
    for held in list(given.values()):
        if isinstance(held, type) and issubclass(held, Page) and held is not Page:
            assert isinstance(held.program(), nu.Nu)
        if isinstance(held, types.FunctionType) and held.__module__ == "example":
            held(*(names[one] for one in inspect.signature(held).parameters if one in names))


async def test_the_executor_of_the_example_goes_on_when_a_block_fails(space):
    await space.open("testing.once")
    good = await space.block("says", "args = {'text': 'a'}")
    bad = await space.block("fails")
    async with Window(space.port) as window:
        at = await shown(window, space.page, good, bad)
        await drew(window, at, good, said="a")
        path = await until(lambda: window.run_of(bad, at))
        await until(lambda: window.tree[path]["state"] == "failed")
        assert window.tree[at]["state"] == "going"
