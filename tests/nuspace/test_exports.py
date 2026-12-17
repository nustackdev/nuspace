"""The top level: the everyday names only, op modules as attributes, op terms that travel."""

from __future__ import annotations

from _support.made import MADE

import nu
import nuspace
from nu.lang import UNSET, wire
from nuspace import ops
from nuspace.cell import Cell
from nuspace.kernel import here


def test_the_top_level_is_the_everyday_list():
    assert sorted(nuspace.__all__) == sorted(
        [
            "Blobs",
            "Cell",
            "Entity",
            "Here",
            "Space",
            "State",
            "atomic",
            "bracketed",
            "cell",
            "cell_body",
            "errors",
            "blobs",
            "load",
            "plane",
            "run",
            "specs",
        ]
    )
    assert nuspace.plane is ops.plane
    assert nuspace.run is ops.run
    assert not hasattr(nuspace, "execs")
    assert not hasattr(ops, "execs")
    assert nuspace.cell_body is nuspace.kernel.cell_body
    assert not hasattr(nuspace.kernel, "supervise")
    assert not hasattr(nuspace, "at")
    assert nuspace.Here is here.Here
    assert nuspace.Cell is Cell
    assert nuspace.Entity is nuspace.entity.Entity
    assert not hasattr(nuspace.specs, "install")


def test_op_terms_go_over_the_wire_to_a_worker():
    """Built in one process, a term runs in another: every interaction an op uses travels."""
    spec = nuspace.specs.cell_spec("testing.text")
    terms = [
        nuspace.plane.add("root", "src", name="k"),
        nuspace.plane.add("root", "src"),
        nuspace.plane.children("p"),
        nuspace.cell.remove(Cell.from_id("p")),
        nuspace.cell.restore(Cell.from_entry("p", "c")),
        nuspace.cell.move(Cell.from_id("p"), before="q"),
        nuspace.cell.transfer(Cell.from_id("p"), "q"),
        nuspace.cell.add("p", "src"),
        nuspace.cell.set_prog("c", "src"),
        nuspace.cell.move(Cell.from_id("c"), after="d"),
        nuspace.cell.transfer(Cell.from_path("/a/c"), "p", name="n"),
        nuspace.cell.rename(Cell.from_id("c"), "n"),
        nuspace.cell.link(Cell.from_id("c"), "p"),
        nuspace.cell.set_classes("c", ["web"]),
        nuspace.cell.exists(Cell.from_id("c")),
        nuspace.cell.title(Cell.from_id("p")),
        (Cell.from_entry(nuspace.Here.cell) / "../x").entry().name,
        nuspace.cell.clear_state("c"),
        (Cell.from_entry(nuspace.Here.cell) / "../x").state(nu.Shape).extract(),
        Cell.from_id("c").entity("testing.Note", "k").extract(),
        spec.install(spec, parent="p", name=UNSET, id_into=UNSET, name_into=UNSET),
    ]
    for term in terms:
        assert isinstance(wire.loads(wire.dumps(term)), nu.Nu)


def test_run_op_terms_go_over_the_wire_to_a_worker():
    """The run ops' terms travel too, and so do the bodies the dispatcher and a plane's prog ship."""
    terms = [
        nuspace.run.add(Cell.from_id("p")),
        nuspace.run.wait("r"),
        nuspace.run.begin("r", version=1, ran="", into=MADE),
        nuspace.run.ensure_child("r", "c", into=MADE),
        nuspace.run.end("r", "a", "ok"),
        nuspace.run.settle("r", version=1, ran="", exit="failed"),
        nuspace.run.restart("r"),
        nuspace.run.stop("r"),
        nuspace.run.child_of("r", "c"),
        nuspace.cell_body(["root", "p"], run="r"),
        nuspace.cell_body(["root", "p", "c"], run="r2", version=1, ran=""),
    ]
    for term in terms:
        assert isinstance(wire.loads(wire.dumps(term)), nu.Nu)
