"""The top level: the everyday names only, op modules as attributes, op terms that travel."""

from __future__ import annotations

import nu
import nuspace
from nu.lang import UNSET, wire
from nuspace import ops
from nuspace.cell import CellRef
from nuspace.kernel import here


def test_the_top_level_is_the_everyday_list():
    assert sorted(nuspace.__all__) == sorted(
        [
            "Blobs",
            "CellRef",
            "Here",
            "Space",
            "State",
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
        ]
    )
    assert nuspace.plane is ops.plane
    assert nuspace.run is ops.run
    assert nuspace.cell_body is nuspace.kernel.cell_body
    assert not hasattr(nuspace.kernel, "supervise")
    assert not hasattr(nuspace, "at")
    assert nuspace.Here is here.Here
    assert nuspace.CellRef is CellRef
    assert not hasattr(nuspace.specs, "install")


def test_op_terms_go_over_the_wire_to_a_worker():
    """Built in one process, a term runs in another: every interaction an op uses travels."""
    spec = nuspace.specs.cell_spec("testing.text")
    terms = [
        nuspace.plane.add("root", "src", name="k"),
        nuspace.plane.add("root", "src"),
        nuspace.plane.children("p"),
        nuspace.cell.remove(CellRef.of("~p")),
        nuspace.cell.restore(CellRef.of_entry("p", "c")),
        nuspace.cell.move(CellRef.of("~p"), before="q"),
        nuspace.cell.transfer(CellRef.of("~p"), "q"),
        nuspace.cell.add("p", "src"),
        nuspace.cell.set_prog("c", "src"),
        nuspace.cell.move(CellRef.of("~c"), after="d"),
        nuspace.cell.transfer(CellRef.of("/a/c"), "p", name="n"),
        nuspace.cell.rename(CellRef.of("~c"), "n"),
        nuspace.cell.link(CellRef.of("~c"), "p"),
        nuspace.cell.set_classes("c", ["web"]),
        nuspace.cell.exists(CellRef.of("~c")),
        nuspace.cell.title(CellRef.of("~p")),
        (CellRef.of(nuspace.Here.cell) / "../x").entry().name,
        nuspace.cell.clear_state("c"),
        (CellRef.of(nuspace.Here.cell) / "../x").state(nu.Shape).extract(),
        CellRef.of("~c").entity("testing.Note")["k"].extract(),
        spec.install(spec, parent="p", name=UNSET, id_into=UNSET, name_into=UNSET),
    ]
    for term in terms:
        assert isinstance(wire.loads(wire.dumps(term)), nu.Nu)


def test_run_op_terms_go_over_the_wire_to_a_worker():
    """The run ops' terms travel too, and so do the bodies the dispatcher and a plane's prog ship."""
    terms = [
        nuspace.run.add(CellRef.of("~p")),
        nuspace.run.wait("r"),
        nuspace.run.end("r", "ok"),
        nuspace.execs.restart("r", "c"),
        nuspace.cell_body(["root", "p"], run="r"),
        nuspace.cell_body(["root", "p", "c"], run="r", key="c", version=1, ran=""),
        nuspace.execs.key_below(["root", "p"], 2, "c"),
    ]
    for term in terms:
        assert isinstance(wire.loads(wire.dumps(term)), nu.Nu)
