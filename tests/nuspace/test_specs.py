"""Specs: what one is, and how it is found."""

from __future__ import annotations

import itertools
import subprocess
import sys
from dataclasses import FrozenInstanceError
from pathlib import Path
from textwrap import dedent

import pytest
import testing_specs

import nu
from nuspace.errors import Exists, Missing, Refused
from nuspace.spec import Spec, find_spec


# --- a Spec ---


@pytest.mark.parametrize("name", ["simple", "agentic.simple", "A_1-x.b.c"])
def test_the_name_of_a_spec_is_slugs_with_dots(name):
    assert Spec(name, "1", testing_specs.echo).name == name


@pytest.mark.parametrize("name", ["", "a.", ".a", "a..b", "a b", None])
def test_any_other_name_is_refused(name):
    with pytest.raises(ValueError, match=r"^the name of a Spec is slugs with dots between them"):
        Spec(name, "1", testing_specs.echo)


@pytest.mark.parametrize("version", ["", None, 0.2])
def test_a_version_is_a_text(version):
    with pytest.raises(ValueError, match=r"^the version of the Spec x is a text"):
        Spec("x", version, testing_specs.echo)


@pytest.mark.parametrize("body", ["echo", nu.Noop()], ids=["text", "term"])
def test_a_body_is_a_function(body):
    with pytest.raises(TypeError, match=r"^the body of the Spec x is a function"):
        Spec("x", "1", body)


def test_a_spec_does_not_change():
    with pytest.raises(FrozenInstanceError):
        Spec("x", "1", testing_specs.echo).version = "2"


# --- finding ---


@pytest.fixture
def package(tmp_path, monkeypatch):
    """Makes a package from the source of its module and returns its name, a new one each time."""
    monkeypatch.syspath_prepend(tmp_path)
    numbers = itertools.count()

    def package(source, name=None):
        module = f"made_{tmp_path.name}_{next(numbers)}".replace("-", "_")
        name = name or module
        (tmp_path / f"{module}.py").write_text(
            "import nu\nfrom nuspace.spec import Spec\n" + dedent(source)
        )
        info = tmp_path / f"{module}-0.dist-info"
        info.mkdir()
        (info / "entry_points.txt").write_text(f"[nuspace.specs]\n{name} = {module}:SPECS\n")
        return name

    return package


GOOD = 'SPECS = (Spec("x", "1", lambda: nu.Int(5)),)'


@pytest.mark.parametrize("name", ["echo", "agentic.simple"])
def test_a_spec_is_found_by_its_package_and_its_name(name):
    (spec,) = [spec for spec in testing_specs.SPECS if spec.name == name]
    assert find_spec(f"testing.{name}") is spec


@pytest.mark.parametrize(
    ("id", "reason"),
    [
        ("testing.nope", "^the package testing has no Spec nope$"),
        ("testing.simple", "^the package testing has no Spec simple$"),
        ("testing.agentic", "^the package testing has no Spec agentic$"),
        ("nope.echo", "^no package nope with Specs is installed$"),
        ("echo", "^'echo' is not the id of a Spec, <package>.<name>$"),
        (".echo", "is not the id of a Spec"),
        ("testing.", "is not the id of a Spec"),
        (None, "^None is not the id of a Spec"),
    ],
)
def test_a_spec_that_is_not_there_is_missing(id, reason):
    with pytest.raises(Missing, match=reason):
        find_spec(id)


@pytest.mark.parametrize(
    ("source", "error", "reason"),
    [
        ("import nope_not_there", ModuleNotFoundError, "No module named 'nope_not_there'"),
        ("SPECS = (", SyntaxError, "never closed"),
        ("", AttributeError, "SPECS"),
        ("raise SystemExit(3)", SystemExit, "3"),
        ("SPECS = 5", Refused, ":SPECS is not a tuple of Specs$"),
        ('SPECS = (Spec("x", "1", print), print)', Refused, "is not a tuple of Specs$"),
        ('SPECS = (Spec("a b", "1", print),)', ValueError, "the name of a Spec"),
    ],
)
def test_a_broken_package_says_what_is_wrong_and_hides_no_other(package, source, error, reason):
    broken, good = package(source), package(GOOD)
    for _ in range(2):
        with pytest.raises(error, match=reason):
            find_spec(f"{broken}.x")
        assert find_spec(f"{good}.x").version == "1"


def test_two_specs_with_one_id_are_refused_and_both_named():
    with pytest.raises(Exists, match=r"^more than one Spec is called testing.twice: ") as raised:
        find_spec("testing.twice")
    for part in ("version='1'", "function echo", "version='2'", "function simple"):
        assert part in str(raised.value)


def test_two_packages_with_one_name_clash_only_where_their_specs_do(package):
    name = package(GOOD)
    package('SPECS = (Spec("x", "2", print), Spec("y", "3", print))', name)
    assert find_spec(f"{name}.y").version == "3"
    with pytest.raises(Exists, match=r"_0:SPECS and .*_1:SPECS$"):
        find_spec(f"{name}.x")


def test_a_package_is_loaded_once_and_only_when_it_is_asked_for(package, tmp_path):
    log = tmp_path / "log"
    noted = f"open({str(log)!r}, 'a').write(__name__ + ' ')\n{GOOD}"
    asked, other = package(noted), package(noted)
    for _ in range(3):
        find_spec(f"{asked}.x")
        with pytest.raises(Missing):
            find_spec(f"{asked}.nope")
    assert log.read_text() == f"{asked} "
    assert other not in sys.modules
    (tmp_path / f"{asked}-0.dist-info" / "entry_points.txt").unlink()
    assert find_spec(f"{asked}.x").version == "1"


def test_a_package_installed_later_is_found(package):
    with pytest.raises(Missing):
        find_spec("later.x")
    assert find_spec(f"{package(GOOD, 'later')}.x").version == "1"


def test_another_process_finds_the_same():
    code = """
        import sys, nuspace
        assert "testing_specs" not in sys.modules
        print(nuspace.spec.find_spec("testing.echo").version)
    """
    env = {"PYTHONPATH": str(Path(testing_specs.__file__).parent)}
    out = subprocess.run(  # noqa: S603
        [sys.executable, "-c", dedent(code)], capture_output=True, check=True, text=True, env=env
    )
    assert out.stdout == "1.2.0\n"


def test_no_body_is_called(package):
    name = package("""
        def body():
            raise ZeroDivisionError

        SPECS = (Spec("x", "1", body),)
    """)
    assert find_spec(f"{name}.x").body.__name__ == "body"
