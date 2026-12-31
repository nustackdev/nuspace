"""Two amounts of one thing in different units. Either one is typed, the other follows.

Only one amount is kept, in the base unit of its kind, and both sides are
views of it.
"""

from __future__ import annotations

import nu
import nustd.kv as kv
import nustd.ui as ui
from nu.lang import UNSET, Unset
from nucell.recipe import Recipe
from nucell.spec import Spec
from nucell_std.state import state
from nuspace.page import made


__all__ = ["CONVERTER", "CONVERTER_RECIPE", "Convert"]


#: The units of each kind as ``(scale, offset)``: ``base = amount * scale + offset``.
KINDS = {
    "Length": {
        "m": (1.0, 0.0),
        "km": (1000.0, 0.0),
        "cm": (0.01, 0.0),
        "mi": (1609.344, 0.0),
        "ft": (0.3048, 0.0),
        "in": (0.0254, 0.0),
    },
    "Mass": {
        "kg": (1.0, 0.0),
        "g": (0.001, 0.0),
        "lb": (0.45359237, 0.0),
        "oz": (0.028349523125, 0.0),
    },
    "Temperature": {
        "°C": (1.0, 273.15),
        "°F": (5 / 9, 459.67 * 5 / 9),
        "K": (1.0, 0.0),
    },
    "Time": {
        "s": (1.0, 0.0),
        "min": (60.0, 0.0),
        "h": (3600.0, 0.0),
        "day": (86400.0, 0.0),
    },
}


@nu.host
def _Units(kind: str) -> list[str]:  # noqa: N802
    """The units of a kind."""
    return list(KINDS[kind])


@nu.host
def _ToBase(amount: float, kind: str, unit: str) -> float:  # noqa: N802
    """An amount in this unit, in the base unit."""
    scale, offset = KINDS[kind][unit]
    return amount * scale + offset


@nu.host
def _FromBase(base: float, kind: str, unit: str) -> float:  # noqa: N802
    """The other way, to six digits: a mile is 1.60934 km, not 1.6093440000000001."""
    scale, offset = KINDS[kind][unit]
    return float(f"{(base - offset) / scale:.6g}")


class Convert(nu.Shape):
    """What it keeps."""

    kind = kv.StrRef.slot()
    left = kv.StrRef.slot()
    right = kv.StrRef.slot()
    #: The amount, in the base unit.
    base = kv.FloatRef.slot()


class Side(ui.Row):
    """An amount and its unit."""

    amount = ui.NumberInputRef.slot(step=0.1)
    unit = ui.SelectRef.slot()


class Sides(ui.Row):
    """The two sides, on top of each other when it is narrow."""

    left = Side.slot(gap=2, grow={"amount": 1}, basis={"unit": 96})
    equals = ui.IconRef.slot(name="arrow-left-right", tone="muted")
    right = Side.slot(gap=2, grow={"amount": 1}, basis={"unit": 96})


class Body(ui.Column):
    """All it draws."""

    kind = ui.SegmentedControlRef.slot(options=list(KINDS), fill=True)
    sides = Sides.slot(gap=3, grow={"left": 1, "right": 1}, stack_below=440)


class View(nu.Shape):
    """Its place on the page."""

    body = Body.slot(gap=4)


def _keep(
    kept: Convert,
    kind: nu.StrArg,
    amount: nu.FloatArg = 1,
    left: nu.StrArg | Unset = UNSET,
    right: nu.StrArg | Unset = UNSET,
) -> nu.Nu:
    """Write ``amount`` in ``left``, to be shown in ``right`` too. Left out, they are the first two of the kind."""
    units = nu.List(_Units(kind))
    left = units[0] if left is UNSET else left
    right = units[1] if right is UNSET else right
    return (
        kept.base.set(_ToBase(amount, kind, left))
        >> kept.kind.set(kind)
        >> kept.left.set(left)
        >> kept.right.set(right)
    )


def converter() -> nu.Nu:
    """Both sides and the kind, kept live both ways."""
    kept, body = state(Convert), View.body
    sides = ((body.sides.left, kept.left), (body.sides.right, kept.right))

    def show(now: nu.Ref) -> nu.Nu:
        kind, *units, base = (now[nr] for nr in range(4))
        shown = body.kind.set(kind)
        for (side, _), unit in zip(sides, units, strict=True):
            shown = shown >> side.unit.set_options(_Units(kind)) >> side.unit.set(unit)
            shown = shown >> side.amount.set(_FromBase(base, kind, unit))
        return shown

    def typed(side: Side, slot: kv.Ref) -> nu.Nu:
        def keep(said: nu.Ref) -> nu.Nu:
            amount = said["value"]
            write = kept.base.set(_ToBase(amount, kept.kind, slot))
            # Cleared, the other side stays as it is.
            return nu.IfDo(nu.Is(amount, None), nu.Noop(), kv.atomic(write))

        return nu.ReactEvery(side.amount.on_change(), keep)

    def picked(side: Side, slot: kv.Ref) -> nu.Nu:
        def keep(said: nu.Ref) -> nu.Nu:
            # One of the kind before may still come after another kind is picked.
            unit = said["value"]
            return kv.atomic(nu.IfDo(nu.List(_Units(kept.kind)).contains(unit), slot.set(unit)))

        return nu.ReactEvery(side.unit.on_change(), keep)

    # All in one read, so a unit is never shown with another kind.
    now = kv.atomic(nu.Tuple.of(kept.kind, kept.left, kept.right, kept.base))
    return ui.boot(body) >> nu.ParallelAsync(
        nu.ReactEvery(body.kind.on_change(), lambda said: kv.atomic(_keep(kept, said["value"]))),
        *(typed(*side) for side in sides),
        *(picked(*side) for side in sides),
        nu.Reconcile(kv.atomic(kept.on_change()), nu.let(show, now=now)),
    )


def _converter(
    kind: nu.StrArg = "Length",
    amount: nu.FloatArg = 1,
    left: nu.StrArg | Unset = UNSET,
    right: nu.StrArg | Unset = UNSET,
) -> nu.Nu:
    """``kind`` is ``Length``, ``Mass``, ``Temperature`` or ``Time``, ``left`` and ``right`` two of its units."""
    return made(
        "converter",
        cls=["block"],
        spec="nuspace.converter",
        version=CONVERTER.version,
        keep=lambda id: kv.atomic(_keep(state(Convert, id), kind, amount, left, right)),
    )


CONVERTER = Spec("converter", "0.1.0", converter)

CONVERTER_RECIPE = Recipe(
    "converter",
    "Length, mass, temperature and time: type on either side, the other follows.",
    _converter,
    {"title": "Unit converter", "icon": "lucide:calculator", "group": "tools", "is_block": True},
)
