"""A space of an older nuspace is refused, and left as it is."""

from __future__ import annotations

import os
import subprocess
import sys

import pytest


def everything(root):
    """What is at ``root`` and below it."""
    return {
        path: (path.stat().st_mtime_ns, path.read_bytes() if path.is_file() else None)
        for path in (root, *root.rglob("*"))
    }


@pytest.mark.parametrize("below", ["", "notes/2026"])
def test_an_old_space_is_refused_and_not_changed(tmp_path, below):
    root = tmp_path / "it"
    (root / "notes/2026").mkdir(parents=True)
    (root / ".nuspace/store").mkdir(parents=True)
    (root / ".nuspace/store/data.mdb").write_bytes(b"old")
    (root / ".nuspace/meta.json").write_text('{"version": "0.9.2"}')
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
    assert everything(root) == before
