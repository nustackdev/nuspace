"""The wire names python's web refs speak are the ones the browser's handlers and emits speak.

Both halves spell every event, write op, command and prop as a string, and a
name only one side knows is dropped in silence. So each pair is read off the
source on both sides here: python's from the ref modules, the browser's from
``pkgs/ts/nuspace-ui/src``.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from nuspace.web.refs import desks, explorer, shell, sidebar, slot, space, toast, tray
from nuspace.web.refs import plane as planes


if TYPE_CHECKING:
    from types import ModuleType


TS = Path(__file__).resolve().parents[2] / "pkgs" / "ts" / "nuspace-ui" / "src"

pytestmark = pytest.mark.skipif(not TS.is_dir(), reason="no browser source next to this checkout")


# --- Reading the browser ------------------------------------------------------


def ts(rel: str) -> str:
    """One browser source file."""
    return (TS / rel).read_text()


def _block(text: str, opener: str) -> str:
    """The braces body after ``opener``, matched by depth."""
    start = text.index(opener)
    i = text.index("{", start)
    depth = 0
    for j in range(i, len(text)):
        if text[j] == "{":
            depth += 1
        elif text[j] == "}":
            depth -= 1
            if depth == 0:
                return text[i + 1 : j]
    msg = f"unclosed block after {opener!r}"
    raise AssertionError(msg)


def type_keys(rel: str, name: str) -> set[str]:
    """The top level keys of ``export type <name> = { ... }``."""
    body = re.sub(r"/\*.*?\*/|//[^\n]*", "", _block(ts(rel), f"export type {name} ="), flags=re.S)
    parts, depth, cur = [], 0, ""
    for ch in body:
        depth += (ch in "{[(") - (ch in "}])")
        if depth == 0 and ch in ";\n":
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    parts.append(cur)
    return {m.group(1) for p in parts if (m := re.match(r'\s*"?([\w.]+)"?\??:', p))}


def str_array(rel: str, name: str) -> set[str]:
    """The strings of ``const <name> ... = [ ... ]``."""
    m = re.search(rf"const {name}\b[^=]*=\s*\[(.*?)\]", ts(rel), re.S)
    assert m, f"{name} not found in {rel}"
    return set(re.findall(r'"([^"]+)"', m.group(1)))


def const_object(rel: str, name: str) -> dict[str, str]:
    """``export const <name> = { key: "value", ... }``, as written."""
    body = _block(ts(rel), f"export const {name} =")
    return dict(re.findall(r'(\w+):\s*"([^"]+)"', body))


def computed_keys(rel: str, opener: str) -> set[str]:
    """The ``[<OBJECT>.<key>]:`` keys of the object right after ``opener``, resolved against ``plane/base/wire.ts``."""
    body = _block(ts(rel), opener)
    keys, depth = set(), 0
    for line in body.splitlines():
        if depth == 0:
            m = re.match(r"\s*\[(\w+)\.(\w+)\]:", line)
            if m:
                keys.add(const_object("plane/base/wire.ts", m.group(1))[m.group(2)])
        depth += line.count("{") - line.count("}") + line.count("(") - line.count(")")
    return keys


def object_keys(rel: str, opener: str) -> set[str]:
    """The keys of the object literal right after ``opener`` (``key:`` at its top level)."""
    body = _block(ts(rel), opener)
    keys, depth = set(), 0
    for line in body.splitlines():
        if depth == 0:
            m = re.match(r"\s*(\w+):", line)
            if m:
                keys.add(m.group(1))
        depth += line.count("{") - line.count("}") + line.count("(") - line.count(")")
    return keys


# --- Reading python -----------------------------------------------------------


def _calls(module: ModuleType, fn: str) -> set[str]:
    """The op of every ``<fn>(<ref>, "<op>", ...)`` in ``module``'s source."""
    tree = ast.parse(Path(module.__file__ or "").read_text())
    return {
        node.args[1].value
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == fn
        and len(node.args) > 1
        and isinstance(node.args[1], ast.Constant)
    }


def writes(module: ModuleType) -> set[str]:
    """Every tagged write op ``module`` ships."""
    return _calls(module, "write")


def channel_events(module: ModuleType) -> set[str]:
    """Every ``<ref>/ops/<op>`` event ``module`` hears."""
    return _calls(module, "event")


def op_of(cls: type) -> str:
    """What a ``Send`` subclass ships as its op: its name in snake_case."""
    return re.sub(r"(?<!^)(?=[A-Z])", "_", cls.__name__).lower()


# --- SpaceRef -----------------------------------------------------------------


def test_space_events_are_the_browsers():
    assert set(space.EVENTS) == type_keys("space/ref.ts", "SpaceEvents")


def test_space_writes_and_answer_land_on_the_store():
    shipped = writes(space) | {op_of(space.Answer)}
    assert shipped == str_array("space/store.ts", "OPS")


def test_space_states_are_the_browsers():
    assert set(space.STATES) == str_array("space/types.ts", "STATES")


# --- ShellRef and the Slot node ----------------------------------------------


def test_shell_events_are_the_browsers():
    assert set(shell.SHELL_EVENTS) == type_keys("slot/shown.ts", "ShellEvents")


def test_shell_writes_are_read():
    assert writes(shell) == {"set_cell_specs", "set_resolved"}
    assert '"set_resolved"' in ts("core/paths.ts")
    assert "cell_specs" in ts("slot/stage.ts")


def test_slot_writes_land_on_the_slot_node():
    assert writes(slot) | writes(explorer) == str_array("slot/state.ts", "OPS")


def test_fallbacks_are_the_browsers():
    assert set(slot.FALLBACKS) == str_array("slot/state.ts", "REASONS")


def test_slot_paths_are_the_browsers():
    address = ts("slot/address.ts")
    assert f'"{slot.SLOTS}"' in address
    assert f'"{slot.UI}"' in address


# --- PlaneRef -----------------------------------------------------------------


def test_plane_wire_type_and_protocol():
    assert f'PLANE_REF = "{planes.PlaneRef._wire_type}"' in ts("plane/base/ref.ts")
    assert f"PROTOCOL = {planes.PROTOCOL};" in ts("plane/base/wire.ts")


@pytest.mark.parametrize(
    ("name", "names"),
    [
        ("ARRANGEMENT", planes.ARRANGEMENT),
        ("MEMBERSHIP", planes.MEMBERSHIP),
        ("VIEWPORT", planes.VIEWPORT),
        ("VIEW", planes.VIEW),
    ],
)
def test_plane_wire_names_are_the_browsers_one_list(name, names):
    """One constants list per category on each side, the same names."""
    assert set(names) == set(const_object("plane/base/wire.ts", name).values())


def test_plane_values_are_the_browsers():
    assert set(planes.view.WIDTHS) == str_array("design/document.ts", "PLANE_WIDTHS")
    assert set(planes.view.FRAMES) == {"full", "bare"}
    assert '=== "bare"' in ts("plane/base/ref.ts")


def test_plane_commands_have_handlers():
    listed = (planes.arrangement.Insert, planes.arrangement.Remove, planes.arrangement.Clear)
    commands = {cls._op for cls in (planes.ScrollTo, planes.Follow, planes.Added, *listed)}
    assert commands == computed_keys("plane/base/ref.ts", "handlers:")
    assert set(planes.ScrollTo._payload_fields) == type_keys("plane/base/ref.ts", "ScrollCommand")


def test_plane_reads_have_readers():
    reads = {planes.viewport.SCROLL, planes.viewport.SIZE}
    assert computed_keys("plane/base/ref.ts", "reads:") == reads


# --- The other static refs ------------------------------------------------------


def test_tray_commands_and_modes():
    assert {op_of(tray.Open), op_of(tray.Close)} == object_keys("tray/ref.ts", "handlers:")
    assert set(tray.MODES) == str_array("tray/ref.ts", "MODES")


def test_sidebar_ops_and_writes():
    assert channel_events(sidebar) == type_keys("sidebar/ops.ts", "Ops")
    assert writes(sidebar) == {"set_registered"}
    assert '"set_registered"' in ts("sidebar/state.ts")


def test_desks_ops_and_writes():
    assert channel_events(desks) == type_keys("core/desks.ts", "DeskOps")
    for op in writes(desks):
        assert f'"{op}"' in ts("core/desks.ts"), op


def test_toast_writes():
    toast_ts = ts("refs/toast.ts")
    assert toast.ToastRef._wire_type == "ToastRef"
    assert 'op !== "show"' in toast_ts
    assert 'op === "created"' in toast_ts


def test_every_wire_type_is_registered():
    registered = ts("refs/register.ts") + ts("refs/desktop.ts") + ts("mobile/refs.ts")
    for cls in (
        space.SpaceRef,
        slot.SlotRef,
        tray.TrayRef,
        toast.ToastRef,
        desks.DesksRef,
        shell.ShellRef,
        sidebar.SidebarRef,
    ):
        assert re.search(rf"\b{cls._wire_type}\b", registered), cls._wire_type
