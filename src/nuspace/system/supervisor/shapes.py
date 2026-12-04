"""The supervisor's own state: its plane's path and a policy per supervised plane, kept in its plane's state."""

from __future__ import annotations

import nu
import nustd.kv
from nuspace.places import at
from nuspace.shapes import ROOT, Space


__all__ = [
    "ALWAYS",
    "NAME",
    "ON_FAILURE",
    "PATH",
    "POLICIES",
    "Policy",
    "Supervised",
    "plane_id",
    "supervised",
    "supervised_of",
]


#: The plane's name under root. A leading dot hides it in the sidebar.
NAME = ".supervisor"

#: Where its install tree puts it.
PATH = "/" + NAME


#: Restart after a failed exit only.
ON_FAILURE = "on-failure"

#: Restart after an ok or a failed exit.
ALWAYS = "always"

#: The policies a plane can be supervised under.
POLICIES = (ON_FAILURE, ALWAYS)


class Supervised(nu.Shape):
    """One supervised plane: ``Policy.planes[plane]``.

    ``policy`` is one of :data:`POLICIES`. ``delay`` is the fixed wait in
    seconds before every restart, absent for the backoff. ``run`` is the
    run the supervisor last asked for, absent before the first: the only
    run of the plane it ever looks at, so runs others start (a tab's, a
    reaction's) are theirs.
    """

    policy = nustd.kv.StrRef.slot()
    delay = nustd.kv.FloatRef.slot()
    run = nustd.kv.StrRef.slot()


class Policy(nu.Shape):
    """The supervisor's state, in its plane's state: the supervised planes by id."""

    planes = nustd.kv.DictRef.slot(Supervised)


def supervised(*, here: bool = False) -> nu.Nu:
    """The supervised planes' ref, by path: one name read. ``here``: from the supervisor's own cell.

    ``here`` is for the supervisor's own cell; every other caller finds the plane by path.
    """
    return (at("..") if here else at(PATH)).state(Policy).planes


def plane_id() -> nu.Str:
    """The supervisor plane's id, ``""`` when it is not installed. One point read."""
    names = Space.indexes.by_name[ROOT].ids
    return nu.Str(nu.If(names.exists(), names.get_item(NAME, ""), ""))


def supervised_of(plane: nu.StrArg) -> nu.Bool:
    """Whether ``plane`` is supervised, ``False`` when no supervisor is installed. Two point reads."""
    held = plane_id()
    policy = at.id(held).state(Policy).planes[plane].policy
    return nu.Bool(nu.If(held == "", False, policy.exists()))
