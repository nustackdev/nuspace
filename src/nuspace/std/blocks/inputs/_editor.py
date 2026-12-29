"""What all inputs share: a field over one value, and its Config.

An input edits a value of its own, until its Config points it at another Block.
Then it edits the value of that one, so two inputs can be views of one value.
Which Block it is, is kept by id, so it may be renamed and moved.

The label is the name of the Block. The rest of the Config is what the kind of
input can be set to, a :class:`Setting` each.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, NamedTuple

import nu
import nustd.kv as kv
import nustd.ui as ui
from nu.lang import UNSET, Unset
from nucell.cell import Cell, known
from nucell.errors import Exists, Refused
from nucell.run import Here
from nucell_std.state import state
from nuspace.page import made


if TYPE_CHECKING:
    from collections.abc import Callable, Sequence


__all__ = [
    "CONTROL",
    "Bounds",
    "Flag",
    "Number",
    "Setting",
    "Target",
    "bounds",
    "editor",
    "keep_bounds",
    "made_input",
]


class Number(nu.Shape):
    """What a number input and a slider edit."""

    number = kv.FloatRef.slot()


class Flag(nu.Shape):
    """What a switch and a checkbox edit."""

    flag = kv.BoolRef.slot()


class Target(nu.Shape):
    """Whose value an input edits."""

    #: The id of a cell. Nothing for its own value.
    target = kv.StrRef.slot()


_FIELD = ui.FieldRef("field")

#: Where the control of an input is: ``CONTROL.to(ui.InputRef)``.
CONTROL = _FIELD.control

_CONFIG = _FIELD.actions.to(
    ui.PopoverRef.slot(icon="settings-2", tooltip="Config", title="Config", width=300, gap=4)
)
_SETTINGS = _CONFIG["settings"].to(ui.ColumnRef.slot(gap=2))
_ITEM = _CONFIG["item"].to(ui.ColumnRef.slot(gap=3))


def _row(section: ui.Ref, label: str) -> ui.FieldRef:
    """A row of the Config: its label, and the control beside it."""
    return section[label.lower()].to(ui.FieldRef.slot(label=label, inline=True, label_width=64))


class Setting(NamedTuple):
    """A row of the Config over something that the input keeps of its own."""

    label: str
    control: nu.shape.Slot
    kept: kv.Ref
    #: What counts while nothing is kept, also once a person clears it.
    default: Any
    #: Sets it on the control of the input.
    apply: Callable[[nu.Nu], nu.Nu]


def _both_ways(kept: kv.Ref, control: ui.Ref, show: nu.Nu) -> nu.Nu:
    """What is typed into ``control`` goes to ``kept``, and ``show`` runs at first and on each change of that."""

    def keep(said: nu.Ref) -> nu.Nu:
        value = said["value"]
        return kv.atomic(nu.IfDo(nu.Is(value, None), kept.erase(), kept.set(value)))

    return nu.ParallelAsync(
        nu.ReactEvery(control.on_change(), keep), nu.Reconcile(kv.atomic(kept.on_change()), show)
    )


def _named(me: Cell, control: ui.Ref) -> nu.Nu:
    """The name of the Block, as the label and in the Config. One that can't be is not taken."""
    show = _FIELD.set_label(me.name) >> control.set(me.name)
    return nu.ParallelAsync(
        nu.ReactEvery(
            control.on_change(),
            lambda said: nu.TryCatch(
                me.set_name(said["value"]), errors=(Exists, Refused), catch=show
            ),
        ),
        nu.Reconcile(me.on_change(), show),
    )


def _pointed(me: Cell, row: ui.FieldRef, control: ui.Ref) -> nu.Nu:
    """The Block that is edited, by its path. A person gives a path from this one, or an id."""
    target = state(Target).target

    def point(said: nu.Ref) -> nu.Nu:
        def to(asked: nu.Ref) -> nu.Nu:
            given = nu.Str(asked)
            # What is no path leads nowhere either.
            by_path = nu.TryCatch(nu.Str(me / given), errors=ValueError, catch=nu.Literal(""))
            found = nu.Str(nu.If(Cell.from_id(given).exists(), given, by_path)).fallback("")
            return nu.IfDo(
                given == "",
                kv.atomic(target.erase()) >> row.set_error(""),
                nu.let(
                    lambda id: nu.IfDo(
                        nu.Str(id) == "",
                        row.set_error(nu.Str("No block at ") + given),
                        kv.atomic(target.set(id)) >> row.set_error(""),
                    ),
                    id=found,
                ),
            )

        return nu.let(to, asked=nu.Str(said["value"]).strip())

    at = Cell.from_id(kv.atomic(target.fallback("")))
    show = control.set(at.path().fallback(kv.atomic(target.fallback(""))))
    return nu.ParallelAsync(
        nu.ReactEvery(control.on_change(), point),
        nu.Reconcile(kv.atomic(target.on_change()), show),
    )


def editor(
    control: ui.Ref,
    value: Callable[[nu.StrArg], kv.Ref],
    shown: Callable[[kv.Ref], nu.Nu],
    settings: Sequence[Setting] = (),
) -> nu.Nu:
    """The program of an input: its control and its Config, kept live both ways.

    Args:
        control: The control, a ref at :data:`CONTROL`.
        value: From the id of a cell to what is edited of it.
        shown: From that to what the control is set to, also when nothing is kept.
        settings: What else there is in the Config.
    """
    me, target = Cell.from_id(Here.cell), state(Target).target
    name = _row(_SETTINGS, "Name").control.to(ui.InputRef.slot(size="sm"))
    rows = [_row(_SETTINGS, one.label).control.to(one.control) for one in settings]
    heading = _ITEM["heading"].to(ui.TextRef.slot(value="Item", size="sm", weight="medium"))
    block = _row(_ITEM, "Block")
    path = block.control.to(ui.InputRef.slot(placeholder="This block", size="sm"))

    def edit(cell: nu.Ref) -> nu.Nu:
        kept = value(cell)
        both = _both_ways(kept, control, control.set(kv.atomic(shown(kept))))
        gone = _FIELD.set_error("The block it edits was removed")
        # Its own value is there for as long as this runs.
        there = nu.Or(nu.Str(cell) == Here.cell, Cell.from_id(cell).path().is_null().not_())
        return nu.ReconcileLatest(
            there,
            Cell.from_id(cell).on_entry_change(),
            lambda there: nu.IfDo(there, _FIELD.set_error("") >> both, gone),
        )

    def set_up(one: Setting, row: ui.Ref) -> nu.Nu:
        now = kv.atomic(one.kept.fallback(one.default))
        return _both_ways(one.kept, row, one.apply(now) >> row.set(now))

    # Drawn in this order, and then filled.
    drawn = nu.Sequential(*(one.init() for one in (control, name, *rows, heading, path)))
    return drawn >> nu.ParallelAsync(
        _named(me, name),
        *(set_up(*one) for one in zip(settings, rows, strict=True)),
        _pointed(me, block, path),
        nu.ReconcileLatest(
            kv.atomic(target.fallback(Here.cell)), kv.atomic(target.on_change()), edit
        ),
    )


def made_input(
    label: nu.StrArg,
    *,
    spec: nu.StrArg,
    version: nu.StrArg,
    keep: Callable[[nu.Ref], nu.Nu],
    target: nu.StrArg | Unset,
) -> nu.Nu:
    """Make an input. The body of their Recipes.

    Args:
        label: Its name, which is its label too: letters, digits, ``-`` and ``_``.
        spec: As in :func:`nuspace.page.made`.
        version: As in :func:`nuspace.page.made`.
        keep: From its id to what writes its value and its settings.
        target: The id of the cell whose value it edits. Left out, its own.

    Raises:
        Missing: There is no such ``target``.
        Refused: ``label`` is no name.
    """

    def kept(id: nu.Ref) -> nu.Nu:
        if target is UNSET:
            return kv.atomic(keep(id))
        return kv.atomic(keep(id) >> state(Target, id).target.set(known(target)))

    return made(label, cls=["block"], spec=spec, version=version, keep=kept)


class Bounds(nu.Shape):
    """What a number input and a slider keep of their own."""

    min = kv.FloatRef.slot()
    max = kv.FloatRef.slot()
    step = kv.FloatRef.slot()


def bounds(control: ui.NumberInputRef | ui.SliderRef) -> list[Setting]:
    """The bounds and the step of ``control``."""
    kept, number = state(Bounds), ui.NumberInputRef.slot
    return [
        Setting("Min", number(size="sm"), kept.min, 0, control.set_min),
        Setting("Max", number(size="sm"), kept.max, 100, control.set_max),
        Setting("Step", number(min=0, step=0.1, size="sm"), kept.step, 1, control.set_step),
    ]


def keep_bounds(cell: nu.StrArg, min: nu.FloatArg, max: nu.FloatArg, step: nu.FloatArg) -> nu.Nu:
    """Write the :class:`Bounds` of ``cell``."""
    kept = state(Bounds, cell)
    return kept.min.set(min) >> kept.max.set(max) >> kept.step.set(step)
