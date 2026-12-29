"""What Blocks over one thing share: their label, and a Config.

Such a Block edits a value or a file of its own, until its Config points it at
another Block. Then it edits that of the other, so two Blocks can be views of
one. Which Block it is, is kept by id, so it may be renamed and moved.

The label is any line of text. While there is none, the name of the Block shows.
The rest of the Config is what the kind of Block can be set to, a
:class:`Setting` each.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, NamedTuple

import nu
import nustd.kv as kv
import nustd.ui as ui
from nu.lang import UNSET, Unset
from nucell.cell import Cell, known
from nucell.run import Here
from nucell_std.state import state
from nuspace.page import made


if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from nucell.spec import Spec


__all__ = [
    "ANY",
    "CONTROL",
    "Keeper",
    "Label",
    "Setting",
    "Target",
    "both_ways",
    "editor",
    "made_editor",
]


class Label(nu.Shape):
    """What a Block is called on its Page."""

    #: One line. Nothing for the name of the cell.
    label = kv.StrRef.slot()


class Target(nu.Shape):
    """What a Block edits."""

    #: The id of a cell. Nothing for its own.
    target = kv.StrRef.slot()


_FIELD = ui.FieldRef("field")

#: Where the control is: ``CONTROL.to(ui.InputRef)``.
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
    """A row of the Config over something that the Block keeps of its own."""

    label: str
    control: nu.shape.Slot
    kept: kv.Ref
    #: What counts while nothing is kept, also once a person clears it.
    default: Any
    #: Sets it on the control.
    apply: Callable[[nu.Nu], nu.Nu]


class Keeper(NamedTuple):
    """The Blocks that one can be pointed at."""

    #: What to call one, as in "No block at ../notes".
    what: str
    #: From the id of a cell to whether it is one.
    is_one: Callable[[nu.StrArg], nu.Nu]


ANY = Keeper("block", lambda cell: Cell.from_id(cell).exists())


def both_ways(kept: kv.Ref, control: ui.Ref, show: nu.Nu) -> nu.Nu:
    """What is typed into ``control`` goes to ``kept``, and ``show`` runs at first and on each change of that."""

    def keep(said: nu.Ref) -> nu.Nu:
        value = said["value"]
        return kv.atomic(nu.IfDo(nu.Is(value, None), kept.erase(), kept.set(value)))

    return nu.ParallelAsync(
        nu.ReactEvery(control.on_change(), keep), nu.Reconcile(kv.atomic(kept.on_change()), show)
    )


def _keep_label(cell: nu.StrArg, text: nu.StrArg) -> nu.Nu:
    """Keep ``text`` as the label of ``cell``, on one line. A blank one is none."""
    kept = state(Label, cell).label

    def keep(line: nu.Ref) -> nu.Nu:
        return kv.atomic(nu.IfDo(nu.Str(line) == "", kept.erase(), kept.set(line)))

    return nu.let(keep, line=nu.Str(" ").join(nu.Str(text).split()))


def _labelled(me: Cell, control: ui.Ref) -> nu.Nu:
    """The label of the Block, on it and in the Config."""
    kept = state(Label).label
    label = nu.Str(kv.atomic(kept)).fallback(me.name)
    show = nu.let(lambda label: _FIELD.set_label(label) >> control.set(label), label=label)
    return nu.ParallelAsync(
        # Shown again too when nothing changes, as what is typed can be another text.
        nu.ReactEvery(
            control.on_change(), lambda said: _keep_label(Here.cell, said["value"]) >> show
        ),
        nu.Reconcile(nu.OnAny(me.on_change(), kv.atomic(kept.on_change())), show),
    )


def _pointed(me: Cell, row: ui.FieldRef, control: ui.Ref, keeper: Keeper) -> nu.Nu:
    """The Block that is edited, by its path. A person gives a path from this one, or an id."""
    target = state(Target).target
    at = Cell.from_id(kv.atomic(target.fallback("")))
    path = at.path().fallback(kv.atomic(target.fallback("")))
    show = control.set(path) >> row.set_error("")

    def point(said: nu.Ref) -> nu.Nu:
        def to(asked: nu.Ref) -> nu.Nu:
            given = nu.Str(asked)
            # What is no path leads nowhere either.
            by_path = nu.TryCatch(nu.Str(me / given), errors=ValueError, catch=nu.Literal(""))
            found = nu.Str(nu.If(Cell.from_id(given).exists(), given, by_path)).fallback("")
            return nu.IfDo(
                given == "",
                kv.atomic(target.erase()) >> show,
                nu.let(
                    lambda id: nu.IfDo(
                        nu.And(nu.Str(id) != "", keeper.is_one(id)),
                        kv.atomic(target.set(id)) >> show,
                        row.set_error(nu.Str(f"No {keeper.what} at ") + given),
                    ),
                    id=found,
                ),
            )

        return nu.let(to, asked=nu.Str(said["value"]).strip())

    return nu.ParallelAsync(
        nu.ReactEvery(control.on_change(), point),
        nu.Reconcile(kv.atomic(target.on_change()), show),
    )


def editor(
    edit: Callable[[nu.Ref], nu.Nu],
    settings: Sequence[Setting] = (),
    keeper: Keeper = ANY,
) -> nu.Nu:
    """The program of a Block with a label and a Config, for as long as it runs.

    Args:
        edit: From the id of a cell to what edits its value, at :data:`CONTROL`.
            Begun again for another cell.
        settings: What else there is in the Config.
        keeper: What it can be pointed at.
    """
    me, target = Cell.from_id(Here.cell), state(Target).target
    label = _row(_SETTINGS, "Label").control.to(ui.InputRef.slot(size="sm"))
    rows = [_row(_SETTINGS, one.label).control.to(one.control) for one in settings]
    heading = _ITEM["heading"].to(ui.TextRef.slot(value="Item", size="sm", weight="medium"))
    block = _row(_ITEM, "Block")
    path = block.control.to(ui.InputRef.slot(placeholder="This block", size="sm"))

    def edit_there(cell: nu.Ref) -> nu.Nu:
        there = Cell.from_id(cell)
        wrong = nu.If(
            # What it keeps itself is there for as long as this runs.
            nu.Str(cell) == Here.cell,
            "",
            nu.If(
                there.path().is_null(),
                "The block it edits was removed",
                nu.If(keeper.is_one(cell), "", f"The block it edits is no {keeper.what}"),
            ),
        )
        return nu.ReconcileLatest(
            wrong,
            there.on_entry_change(),
            lambda wrong: _FIELD.set_error(wrong) >> nu.IfDo(nu.Str(wrong) == "", edit(cell)),
        )

    def set_up(one: Setting, row: ui.Ref) -> nu.Nu:
        now = kv.atomic(one.kept.fallback(one.default))
        return both_ways(one.kept, row, one.apply(now) >> row.set(now))

    # Drawn in this order, and then filled.
    drawn = nu.Sequential(*(one.init() for one in (label, *rows, heading, path)))
    return drawn >> nu.ParallelAsync(
        _labelled(me, label),
        *(set_up(*one) for one in zip(settings, rows, strict=True)),
        _pointed(me, block, path, keeper),
        nu.ReconcileLatest(
            kv.atomic(target.fallback(Here.cell)), kv.atomic(target.on_change()), edit_there
        ),
    )


def made_editor(
    spec: Spec,
    label: nu.StrArg,
    *,
    keep: Callable[[nu.Ref], nu.Nu],
    target: nu.StrArg | Unset,
    keeps: Callable[[nu.StrArg], nu.Nu] = ANY.is_one,
) -> nu.Nu:
    """Make a Block with a label and a Config. The body of their Recipes.

    Args:
        spec: Its Spec, one of nuspace. The cell has the name of that.
        label: Any line of text, ``""`` for none.
        keep: From its id to what writes its value and its settings, in one commit with the rest.
        target: The id of the cell whose value it edits. Left out, its own.
        keeps: Whether a cell can be that ``target``, as in :class:`Keeper`.

    Raises:
        Missing: There is no such ``target``.
        ValueError: ``target`` is no cell for it.
    """

    def kept(id: nu.Ref) -> nu.Nu:
        own = keep(id) >> _keep_label(id, label)
        if target is UNSET:
            return kv.atomic(own)
        fits = nu.let(lambda there: keeps(there), there=known(target))
        why = f"A block of {spec.name} can't edit what ", target, " keeps"
        point = state(Target, id).target.set(target)
        return kv.atomic(nu.Ensure(fits, *why, exc_cls=ValueError) >> own >> point)

    return made(
        spec.name, cls=["block"], spec=f"nuspace.{spec.name}", version=spec.version, keep=kept
    )
