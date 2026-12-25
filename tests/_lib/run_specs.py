"""The Specs of the package ``running``: small programs that say what they do in ``Held.log``."""

from __future__ import annotations

import os

from cell_model import Held

import nu
from nuspace.cell import Cell
from nuspace.run import Here
from nuspace.spec import Spec


__all__ = ["GIVEN", "ME", "SPECS", "log"]


#: The cell whose program is running.
ME = Cell(Here.cell)


#: The programs of ``given``, by key.
GIVEN = {}


def log(*values):
    """Note each of ``values``, a read of nothing as ``None``."""
    noted = [Held.log.append(nu.Object(value).fallback(None)) for value in values]
    return nu.Sequential(*noted)


def say(text="hi", *, loud=False, then=None):
    """Says ``text``. ``loud`` is decided on while it is built."""
    said = log(text + "!" if loud else text)
    return said if then is None else said >> then


def kinds(**values):
    """Says of what type each value was when the body got it."""
    return log(*(f"{name}: {type(value).__name__}" for name, value in values.items()))


def given(key):
    """The program that a test put in ``GIVEN``."""
    return GIVEN[key]


def where(path="."):
    """Says to which cell ``path`` leads from the one that runs."""
    return log(ME.at(path))


def needs(name, size=1):
    return log(name, size)


def raises():
    raise KeyError("in the body")


def returns():
    return 5


def lawless():
    return nu.Race(nu.Int(1), nu.Int(2))


def built_in():
    """Says in which process it was built."""
    return log(os.getpid())


BODIES = say, kinds, given, where, needs, raises, returns, lawless, built_in

SPECS = tuple(Spec(body.__name__, "0.1.0", body) for body in BODIES)
