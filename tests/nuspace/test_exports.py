"""What ``nuspace`` exports, and what importing it does not pull in."""

from __future__ import annotations

import ast
import json
import subprocess
import sys
from pathlib import Path
from textwrap import dedent

import pytest

import nuspace


SOURCE = Path(nuspace.__file__).parent

#: Each layer, and what of nuspace it may import.
LAYERS = {
    "errors": set(),
    "lang": {"lang", "errors"},
    "store": {"store", "lang", "errors"},
    "cell": {"cell", "store", "lang", "errors"},
    "spec": {"spec", "lang", "errors"},
    "run": {"run", "spec", "cell", "store", "lang", "errors"},
}


#: What is public, by area.
AREAS = {
    "cell": {
        "Cell",
        "add",
        "attach",
        "del_attribute",
        "detach",
        "edit",
        "make",
        "set_attribute",
        "set_content",
    },
    "errors": {"Exists", "Missing", "NuspaceError", "Refused", "Unbuildable"},
    "run": {"Here", "Run", "add", "end", "run", "runs_of"},
    "spec": {"GROUP", "Spec", "find_spec"},
}


def test_nuspace_exports_its_areas_and_each_these_names():
    assert set(nuspace.__all__) == {*AREAS, "store"}
    for area, names in AREAS.items():
        assert set(getattr(nuspace, area).__all__) == names
    assert {"ROOT", "Space", "init_space"} <= set(nuspace.store.__all__)


MODULES = sorted(
    ".".join(("nuspace", *path.relative_to(SOURCE).with_suffix("").parts)).removesuffix(".__init__")
    for path in SOURCE.rglob("*.py")
)


def test_any_module_can_be_the_first_one_imported():
    code = """
        import importlib, sys
        for name in sys.argv[1:]:
            for loaded in [name for name in sys.modules if name.partition(".")[0] == "nuspace"]:
                del sys.modules[loaded]
            importlib.import_module(name)
            import nuspace
            nuspace.cell.add, nuspace.run.run
    """
    subprocess.run([sys.executable, "-c", dedent(code), *MODULES], check=True)  # noqa: S603


@pytest.mark.parametrize("layer", ["", *(f".{layer}" for layer in LAYERS), ".cell.ops", ".run.ops"])
def test_every_exported_name_is_there(layer):
    module = sys.modules["nuspace" + layer]
    assert len(set(module.__all__)) == len(module.__all__)
    for name in module.__all__:
        assert hasattr(module, name)


def test_importing_nuspace_pulls_in_no_server_and_no_package():
    code = "import sys, json, nuspace; print(json.dumps(sorted(sys.modules)))"
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, check=True)  # noqa: S603
    loaded = json.loads(out.stdout)
    ours = {name.split(".")[1] for name in loaded if name.startswith("nuspace.")}
    assert ours == set(LAYERS)
    for name in ("uvicorn", "starlette", "websockets", "redis", "nuverse"):
        assert name not in loaded
    for name in ("nustd.ui", "nustd.http", "nustd.service", "nustd.ws_server", "nustd.mp_pool"):
        assert name not in loaded


def imported(path):
    """The parts of nuspace that the module at ``path`` imports, also inside functions."""
    parts = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level != 1:
            module = f"nuspace.{node.module or ''}" if node.level else node.module
            names = [f"{module}.{alias.name}".replace("..", ".") for alias in node.names]
        else:
            continue
        parts |= {name.split(".")[1] for name in names if name.startswith("nuspace.")}
    return parts


@pytest.mark.parametrize("layer", LAYERS)
def test_a_layer_imports_only_the_ones_below_it(layer):
    """In one direction: ``lang``, ``store``, ``cell``. ``spec`` is beside the last two, ``run`` on top."""
    paths = [SOURCE / f"{layer}.py"] if layer == "errors" else [*(SOURCE / layer).rglob("*.py")]
    assert paths
    for path in paths:
        assert imported(path) <= LAYERS[layer], path


@pytest.mark.parametrize("module", ["cell/cell", "cell/find", "cell/walk", "run/record"])
def test_what_reads_does_not_import_the_ops(module):
    for node in ast.walk(ast.parse((SOURCE / f"{module}.py").read_text())):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names = [getattr(node, "module", None) or "", *(alias.name for alias in node.names)]
            assert not any("ops" in name.split(".") for name in names)
