"""The web's Specs endpoint: the installed specs scanned live through ``nustd.sys``, kept, scanned again."""

from __future__ import annotations

import sys
import textwrap

import pytest

import nu
from nuspace.specs import GROUP, RegistryWarning
from nuspace.web.specs import Specs, listing, rescan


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


def _scan(term):
    nu.run(term)


def test_scans_on_first_need_and_keeps_the_listing(site):
    _package(site, "s4apkg_a", "Alpha")
    specs = Specs(packages=["s4apkg_a"])
    with pytest.raises(LookupError):
        _ = specs.registry
    _scan(listing(specs))
    assert list(specs.registry.planes) == ["s4apkg_a.one"]
    held = specs.registry
    _scan(listing(specs))
    assert specs.registry is held


def _ours(specs: Specs) -> set[str]:
    return {name for name in specs.registry.planes if name.startswith("s4apkg")}


def test_a_rescan_picks_up_a_package_installed_since(site):
    _package(site, "s4apkg_a", "Alpha")
    specs = Specs()
    _scan(listing(specs))
    assert _ours(specs) == {"s4apkg_a.one"}
    _package(site, "s4apkg_b", "Beta")
    _scan(listing(specs))
    assert _ours(specs) == {"s4apkg_a.one"}
    _scan(rescan(specs))
    assert _ours(specs) == {"s4apkg_a.one", "s4apkg_b.one"}


def test_a_package_named_but_not_installed_is_refused(site):
    _package(site, "s4apkg_a", "Alpha")
    specs = Specs(packages=["s4apkg_a", "s4apkg_nobody"])
    with pytest.raises(LookupError, match="s4apkg_nobody"):
        _scan(listing(specs))
    assert specs.held is None


def test_no_package_named_lists_nothing(site):
    _package(site, "s4apkg_a", "Alpha")
    specs = Specs(packages=())
    _scan(listing(specs))
    assert dict(specs.registry.planes) == {}


def test_a_package_that_fails_to_load_is_skipped_with_a_warning(site):
    _package(site, "s4apkg_a", "Alpha")
    (site / "s4apkg_a.py").write_text("raise RuntimeError('broken')\n")
    specs = Specs(packages=["s4apkg_a"])
    with pytest.warns(RegistryWarning, match="s4apkg_a"):
        _scan(listing(specs))
    assert dict(specs.registry.planes) == {}


def test_every_installed_package_when_none_named(site):
    _package(site, "s4apkg_a", "Alpha")
    specs = Specs()
    _scan(listing(specs))
    assert "s4apkg_a.one" in specs.registry.planes
