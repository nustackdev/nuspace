"""A space on this machine: what is made on disk, who is refused, and a program from outside."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone

import pytest
from opened import OpenedSpace

import nu
import nuspace
from nucell.cell import Cell
from nucell.store import ROOT
from nuspace.std.spaces import local
from nustd.fs import FsLocked


pytestmark = pytest.mark.timeout(60)

OURS = {"assembly": "nuspace.local", "format": 1, "made_at": "2026-12-29T10:00:00+00:00"}
OLD = "older nuspace, .*Nothing was changed.*uvx nuspace@0.9.2 run"

#: What is in the data dir, and what is said of it.
REFUSED = {
    "0.9": ({"meta.json": '{"assembly": "local", "made_at": "x", "init": true}'}, OLD),
    "0.9 without a meta": ({"store/space.db": "old"}, OLD),
    "older": ({"kernel.sqlite": "old"}, OLD),
    "another assembly": (
        {"meta.json": json.dumps(OURS | {"assembly": "team.cluster"}), "stores/store.db": "theirs"},
        "a space of team.cluster",
    ),
    "another format": ({"meta.json": json.dumps(OURS | {"format": 2})}, "the format 2"),
    "no json": ({"meta.json": '{"assembly": "nusp', "stores/store.db": "ours"}, "can't be read"),
    "no text": ({"meta.json": b"\xff\xfe"}, "can't be read"),
    "null": ({"meta.json": "null"}, "can't be read"),
    "a list": ({"meta.json": "[1]"}, "can't be read"),
    "another json": ({"meta.json": '{"format": 1}'}, "can't be read"),
}


def filled(root, files):
    """A space at ``root`` with these files in its data dir."""
    for name, held in files.items():
        file = root / ".nuspace" / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(held if isinstance(held, bytes) else held.encode())
    # Its own Specs would be the next thing written.
    (root / "specs").mkdir(parents=True)
    (root / "specs/space.py").write_text("SPECS = RECIPES = ()\n")
    return root


def everything(root):
    """What is at ``root`` and below it."""
    return {
        path: (path.stat().st_mtime_ns, path.read_bytes() if path.is_file() else None)
        for path in (root, *root.rglob("*"))
    }


def ran(root):
    return local.run(root, host="127.0.0.1", port=1, open_browser=False)


def opened(root):
    return local.open(root, body=nu.Int(5))


@pytest.mark.parametrize("term", [ran, opened])
def test_building_touches_nothing(tmp_path, term):
    old, paths = filled(tmp_path / "old", REFUSED["0.9"][0]), list(sys.path)
    before = everything(tmp_path)
    term(old)
    term(tmp_path / "none")
    term("~/none")
    term(nu.Str("a") + "b")
    assert everything(tmp_path) == before
    assert sys.path == paths


@pytest.mark.parametrize("term", [ran, opened])
@pytest.mark.parametrize("name", REFUSED)
def test_what_is_not_ours_to_open_is_refused_and_not_changed(tmp_path, name, term):
    files, said = REFUSED[name]
    root, paths = filled(tmp_path / "it", files), list(sys.path)
    before = everything(root)
    with pytest.raises(local.SpaceRefused, match=said):
        nu.run_in_loop(term(root))
    assert everything(root) == before
    assert sys.path == paths


def test_open_makes_no_space(tmp_path):
    file = tmp_path / "file"
    file.touch()
    before = everything(tmp_path)
    for root in (tmp_path / "none", file, tmp_path):
        with pytest.raises(local.SpaceRefused, match=f"There is no space at {root}"):
            nu.run_in_loop(opened(root))
    assert everything(tmp_path) == before


async def test_a_space_says_what_made_it_and_takes_programs_while_it_runs(tmp_path, monkeypatch):
    space = OpenedSpace(tmp_path / "it")
    file = space.root / ".nuspace/meta.json"
    async with space:
        meta = json.loads(file.read_text())
        assert {path.name for path in file.parent.iterdir()} == {"meta.json", "stores", "infra"}
        assert {"store.db", "state.db"} <= {
            path.name for path in (file.parent / "stores").iterdir()
        }
        made_at = datetime.fromisoformat(meta["made_at"])
        assert meta == OURS | {"made_at": meta["made_at"]}
        assert made_at.utcoffset() == timedelta(0)
        assert datetime.now(timezone.utc) - made_at < timedelta(minutes=1)
        (page,) = await space.run(nuspace.add("nuspace.page", ROOT))
        # A path as a person writes it, from where they are.
        monkeypatch.chdir(tmp_path)
        monkeypatch.setenv("HOME", str(tmp_path))
        for root in ("it", "~/it"):
            term = local.open(root, body=nu.Str(Cell.from_id(page).path()))
            assert (await nu.arun(term))[0] == "/page"
        with pytest.raises(FsLocked):
            await nu.arun(ran(space.root))
    # The file stays as it is, and one from before there was any gets it.
    kept = file.read_bytes()
    async with space:
        assert file.read_bytes() == kept
    file.unlink()
    async with space:
        assert json.loads(file.read_text())["assembly"] == "nuspace.local"
        assert await space.run(nu.Str(Cell.from_id(page).path())) == "/page"


async def test_a_program_works_in_a_space_that_is_stopped_and_starts_nothing(tmp_path):
    space = OpenedSpace(tmp_path / "it")
    async with space:
        pass
    infra = everything(space.root / ".nuspace/infra")
    (page,) = await space.run(nuspace.add("nuspace.page", ROOT))
    await space.run(nuspace.add("nuspace.markdown", page, text="hi"))
    await space.run(Cell.from_id(page).set_name("plan"))
    assert everything(space.root / ".nuspace/infra") == infra
    async with space:
        assert await space.run(nu.Str(Cell.from_id(page).path())) == "/plan"
        assert await space.run(Cell.from_id(page).children().count()) == 1


@pytest.mark.parametrize("below", ["", "notes/2026"])
def test_the_command_says_why_a_space_is_refused(tmp_path, below):
    root = filled(tmp_path / "it", REFUSED["0.9"][0])
    (root / "notes/2026").mkdir(parents=True)
    before = everything(root)
    # Below a space, no path is needed to mean it.
    said = subprocess.run(  # noqa: S603
        [sys.executable, "-m", "nuspace._cli", "run", *(() if below else (str(root),))],
        cwd=root / below,
        env={**os.environ, "HOME": str(tmp_path / "home"), "NUSPACE_TELEMETRY": "0"},
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert said.returncode == 1
    words = " ".join((said.stdout + said.stderr).split())
    assert "older nuspace" in words
    assert "uvx nuspace@0.9.2 run" in words
    assert "Traceback" not in words
    assert everything(root) == before
