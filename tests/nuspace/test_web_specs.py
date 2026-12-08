"""The web's Specs endpoint: the installed specs scanned live through ``nustd.sys``, held as data, scanned again."""

from __future__ import annotations

import sys
import textwrap

import pytest

import nu
from nuspace.specs import GROUP, RegistryWarning
from nuspace.web.ops.specs import EMPTY, held, listing, registry, rescan, scan


def _package(root, name: str, label: str) -> None:
    """A fake installed package ``name`` registering one PlaneSpec under the extensions group."""
    (root / f"{name}.py").write_text(
        textwrap.dedent(
            f"""
            from nuspace.specs import Extension, PlaneSpec

            EXT = Extension(planes=(PlaneSpec("one", {label!r}, install=lambda spec, **placement: None),))
            """
        )
    )
    dist = root / f"{name}-0.1.dist-info"
    dist.mkdir()
    (dist / "METADATA").write_text(f"Metadata-Version: 2.1\nName: {name}\nVersion: 0.1\n")
    (dist / "entry_points.txt").write_text(f"[{GROUP}]\n{name} = {name}:EXT\n")


@pytest.fixture
def site(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(tmp_path))
    yield tmp_path
    for mod in [m for m in sys.modules if m.startswith("s4apkg")]:
        del sys.modules[mod]


def _ours(listed: dict) -> set[str]:
    return {e["name"] for e in listed["planes"] if e["name"].startswith("s4apkg")}


async def _held(store, *steps: nu.Nu) -> dict:
    """``steps`` run on ``store``, then the listing it holds."""
    for step in steps:
        await store.run(step)
    return await store.read(held())


async def test_a_scan_holds_the_listing_as_plain_data(site, store):
    _package(site, "s4apkg_a", "Alpha")
    listed = await _held(store, scan(["s4apkg_a"]))
    assert listed["packages"] == ["s4apkg_a"]
    assert [e["name"] for e in listed["planes"]] == ["s4apkg_a.one"]
    assert listed["planes"][0]["label"] == "Alpha"
    assert listed["plane_labels"] == {"s4apkg_a.one": "Alpha"}
    assert (listed["cells"], listed["cell_labels"], listed["cell_icons"]) == ([], {}, {})


async def test_nothing_scanned_holds_the_empty_listing(store):
    assert await _held(store) == EMPTY


def test_the_registry_yields_the_specs(site):
    _package(site, "s4apkg_a", "Alpha")
    reg = nu.run(registry(["s4apkg_a"]))[0]
    assert list(reg.planes) == ["s4apkg_a.one"]


async def test_a_rescan_picks_up_a_package_installed_since(site, store):
    _package(site, "s4apkg_a", "Alpha")
    first = await _held(store, scan())
    assert _ours(first) == {"s4apkg_a.one"}
    assert first["packages"] is None
    _package(site, "s4apkg_b", "Beta")
    assert _ours(await _held(store)) == {"s4apkg_a.one"}
    again = await _held(store, rescan())
    assert _ours(again) == {"s4apkg_a.one", "s4apkg_b.one"}


async def test_a_rescan_keeps_the_packages_taken(site, store):
    _package(site, "s4apkg_a", "Alpha")
    _package(site, "s4apkg_b", "Beta")
    listed = await _held(store, scan(["s4apkg_a"]), rescan())
    assert listed["packages"] == ["s4apkg_a"]
    assert _ours(listed) == {"s4apkg_a.one"}


def test_a_package_named_but_not_installed_is_refused(site):
    _package(site, "s4apkg_a", "Alpha")
    with pytest.raises(LookupError, match="s4apkg_nobody"):
        nu.run(listing(["s4apkg_a", "s4apkg_nobody"]))


async def test_a_refused_scan_keeps_what_was_held(site, store):
    _package(site, "s4apkg_a", "Alpha")
    before = await _held(store, scan(["s4apkg_a"]))
    with pytest.raises(LookupError, match="s4apkg_nobody"):
        await store.run(scan(["s4apkg_nobody"]))
    assert await _held(store) == before


def test_no_package_named_lists_nothing(site):
    _package(site, "s4apkg_a", "Alpha")
    assert nu.run(listing([]))[0]["planes"] == []


def test_a_package_that_fails_to_load_is_skipped_with_a_warning(site):
    _package(site, "s4apkg_a", "Alpha")
    (site / "s4apkg_a.py").write_text("raise RuntimeError('broken')\n")
    with pytest.warns(RegistryWarning, match="s4apkg_a"):
        listed = nu.run(listing(["s4apkg_a"]))[0]
    assert listed["planes"] == []


def test_every_installed_package_when_none_named(site):
    _package(site, "s4apkg_a", "Alpha")
    assert "s4apkg_a.one" in {e["name"] for e in nu.run(listing())[0]["planes"]}
