"""What the ops share: how arguments are held, what a value may be, and who has a name.

The parts an op is made of, here and in the modules beside, are terms over
refs with no ``atomic``. The op around them reads the arguments into
:class:`Args` and brackets it all once.
"""

from __future__ import annotations

import nu
import nustd.kv as kv
from nu.lang import UNSET, is_null
from nuspace.errors import Exists, Refused
from nuspace.lang.slug import TAKEN, is_attribute_name, is_slug, is_spec_id
from nuspace.store import Space


__all__ = [
    "Args",
    "AttributeName",
    "AttributeValue",
    "Attributes",
    "Slug",
    "Slugs",
    "SpecArgs",
    "SpecId",
    "SpecVersion",
    "free_name",
    "given",
    "take_name",
]


class Args(nu.Shape):
    """What an op was given, each read once. Only the slots it was given are there."""

    cell = nu.StrRef.slot()
    parent = nu.StrRef.slot()
    first = nu.BoolRef.slot()
    before = nu.StrRef.slot()
    after = nu.StrRef.slot()
    # Anything until it is checked.
    name = nu.ObjectRef.slot()
    classes = nu.ObjectRef.slot()
    attributes = nu.ObjectRef.slot()
    value = nu.ObjectRef.slot()
    spec = nu.ObjectRef.slot()
    version = nu.ObjectRef.slot()
    args = nu.ObjectRef.slot()


@nu.host
def _Given(value: object, what: str) -> object:  # noqa: N802
    if is_null(value):
        msg = f"{what} is missing: {value!r}"
        raise Refused(msg)
    return value


def given(**args: object) -> dict[str, nu.Nu]:
    """The arguments that were given, as values for a ``let``. One that reads NULL is refused.

    Each has an ``atomic`` of its own, which makes plain data of a stored dict
    or list. Without it a view is held, and shows what the op writes.
    """
    return {
        what: _Given(kv.atomic(nu.Object(arg)), what)
        for what, arg in args.items()
        if arg is not UNSET
    }


# --- what a value may be: each yields it, or refuses ---


@nu.host
def Slug(name: object) -> str:  # noqa: N802
    """The name of a cell."""
    if not is_slug(name):
        msg = f"the name {name!r} is not a slug"
        raise Refused(msg)
    return name


@nu.host
def Slugs(classes: object) -> list[str]:  # noqa: N802
    """A whole class. A bare string is not one."""
    if not (isinstance(classes, (list, tuple)) and all(map(is_slug, classes))):
        msg = f"the class {classes!r} is not a list of slugs"
        raise Refused(msg)
    return list(classes)


def _attribute_name(name: object) -> str:
    if not is_attribute_name(name):
        msg = f"the attribute {name!r} is not a slug, or is called {', '.join(TAKEN)}"
        raise Refused(msg)
    return name


def _attribute_value(value: object, name: str) -> str | int | float | bool:
    if type(value) not in (str, int, float, bool):
        kind = type(value).__name__
        msg = f"the attribute {name} is of type {kind}, not a str, int, float or bool"
        raise Refused(msg)
    return value


AttributeName = nu.host(_attribute_name, name="AttributeName")
AttributeValue = nu.host(_attribute_value, name="AttributeValue")


@nu.host
def Attributes(attributes: object) -> dict[str, str | int | float | bool]:  # noqa: N802
    """All attributes of a cell."""
    if not isinstance(attributes, dict):
        msg = f"the attributes {attributes!r} are not a dict"
        raise Refused(msg)
    return {_attribute_name(name): _attribute_value(v, name) for name, v in attributes.items()}


@nu.host
def SpecId(spec: object) -> str:  # noqa: N802
    """The id of a Spec. Whether there is one is not asked."""
    if not is_spec_id(spec):
        msg = f"{spec!r} is not the id of a Spec, <package>.<name>"
        raise Refused(msg)
    return spec


@nu.host
def SpecVersion(version: object) -> str:  # noqa: N802
    """The version of a Spec."""
    if not (isinstance(version, str) and version):
        msg = f"the version {version!r} is not a text, or is empty"
        raise Refused(msg)
    return version


@nu.host
def SpecArgs(args: object) -> str:  # noqa: N802
    """The args for a Spec, as source. They are not run."""
    if not isinstance(args, str):
        msg = f"the args are of type {type(args).__name__}, not a text"
        raise Refused(msg)
    return args


# --- names among siblings ---


def take_name(cell: nu.Ref, parent: nu.Ref) -> nu.Nu:
    """Give ``cell`` its name among the children of ``parent``. Refused when one has it."""
    name, names = Space.nodes[cell].name, Space.indexes.by_name[parent].ids
    taken = nu.Reject(
        names.contains(name), "the name ", name, " is taken in ", parent, exc_cls=Exists
    )
    return taken >> names.set_item(name, cell)


def free_name(cell: nu.Ref, parent: nu.Ref) -> nu.Nu:
    """Free the name ``cell`` has among the children of ``parent``."""
    return Space.indexes.by_name[parent].ids.del_item(Space.nodes[cell].name)
