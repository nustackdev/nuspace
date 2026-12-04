"""The top level: the everyday names only, op modules as attributes, op terms that travel."""

from __future__ import annotations

import nu
import nuspace
from nu.lang import wire
from nuspace import ops, places


def test_the_top_level_is_the_everyday_list():
    assert sorted(nuspace.__all__) == sorted(
        [
            "Blobs",
            "Cell",
            "CellPath",
            "Space",
            "State",
            "at",
            "atomic",
            "bracketed",
            "cell",
            "cell_body",
            "errors",
            "execs",
            "blobs",
            "load",
            "plane",
            "run",
            "specs",
            "supervise",
            "until_no_live_runs",
        ]
    )
    assert nuspace.plane is ops.plane
    assert nuspace.run is ops.run
    assert nuspace.supervise is nuspace.kernel.supervise
    assert nuspace.at is places.at
    assert nuspace.Cell is places.Cell
    assert nuspace.CellPath is places.CellPath
    assert nuspace.specs.install is nuspace.specs.ops.install


def test_op_terms_go_over_the_wire_to_a_worker():
    """Built in one process, a term runs in another: every interaction an op uses travels."""
    spec = nuspace.specs.PlaneSpec("x", "X", prog="src")
    terms = [
        nuspace.plane.add("root", "src", name="k"),
        nuspace.plane.add("root", "src"),
        nuspace.plane.children("p"),
        nuspace.cell.remove("p"),
        nuspace.cell.restore(nuspace.Cell.of("c", via="p")),
        nuspace.cell.move("p", before="q"),
        nuspace.cell.transfer("p", "q"),
        nuspace.cell.add("p", "src"),
        nuspace.cell.set_prog("c", "src"),
        nuspace.cell.move("c", after="d"),
        nuspace.cell.transfer(nuspace.at("/a/c"), "p", name="n"),
        nuspace.cell.rename("c", "n"),
        nuspace.cell.link("c", "p"),
        nuspace.cell.set_classes("c", ["web"]),
        nuspace.cell.exists("c"),
        nuspace.cell.title("p"),
        nuspace.at("../x").path,
        nuspace.cell.clear_state("c"),
        nuspace.at("../x").state(nu.Shape).extract(),
        nuspace.at.id("c").entity("testing.Note")["k"].extract(),
        nuspace.plane.add("root", spec=spec),
    ]
    for term in terms:
        assert isinstance(wire.loads(wire.dumps(term)), nu.Nu)


def test_run_op_terms_go_over_the_wire_to_a_worker():
    """The run ops' terms travel too, and so do the bodies the dispatcher and ``supervise`` ship."""
    terms = [
        nuspace.run.add("p"),
        nuspace.run.wait("r"),
        nuspace.run.end("r", "ok"),
        nuspace.execs.restart("r", "c"),
        nuspace.cell_body(["root", "p"], run="r"),
        nuspace.cell_body(["root", "p", "c"], run="r", key="c", version=1, ran=""),
        nuspace.supervise(),
        nuspace.until_no_live_runs(),
    ]
    for term in terms:
        assert isinstance(wire.loads(wire.dumps(term)), nu.Nu)
