"""Find a Spec by its id, give it to a cell, and read back what the cell holds.

Run it::

    .venv/bin/python examples/specs.py

The Spec is found as in any installed package. What makes this directory one is
``examples-0.dist-info`` beside this file: it says that the package ``examples``
lists its Specs in ``specs.SPECS``. A real package says so in its ``pyproject.toml``.
"""

from __future__ import annotations

import nu
import nustd.kv as kv
from nuspace.cell import Cell, add, set_content
from nuspace.errors import Missing
from nuspace.spec import Spec, find_spec
from nuspace.store import Space, init_space


def countdown(start: nu.IntArg) -> nu.Nu:
    """Print the numbers from ``start`` down to 1."""
    return nu.ForRangeDo(0, start, lambda n: nu.print(nu.Int(start) - n))


SPECS = (Spec("countdown", "0.1.0", countdown),)

root, rocket, plain = (Cell.from_path(path) for path in ("/", "/rocket", "/plain"))


def show(cell: Cell) -> nu.Nu:
    """Print what ``cell`` holds."""
    held = (value.fallback("none") for value in (cell.spec, cell.version, cell.args))
    return nu.print(cell.path(), *held, sep=" | ")


def changes(spec: str, version: str) -> nu.Nu:
    """Two cells and their content. Nothing here looks the Spec up or runs its args."""
    return (
        init_space()
        >> add(root, "rocket", spec=spec, version=version, args='args = {"start": 3}')
        >> add(root, "plain")
        >> show(rocket)
        >> show(plain)
        >> nu.print("- give plain what rocket has, with other args")
        >> set_content(plain, rocket.spec, rocket.version, 'args = {"start": 5}')
        >> show(plain)
        >> nu.print("- a Spec that is not installed can be written down too")
        >> set_content(plain, "elsewhere.agentic.simple", "2.0")
        >> show(plain)
        >> nu.print("- what is not an id can't")
        >> nu.TryCatch(
            set_content(plain, "countdown", "0.1.0"),
            catch=lambda error: nu.print("refused:", error),
        )
        >> show(plain)
    )


def main() -> None:
    id = "examples.countdown"
    spec = find_spec(id)
    print("found", id, spec.version, "with the body", spec.body.__name__)
    for missing in ("examples.nope", "elsewhere.agentic.simple"):
        try:
            find_spec(missing)
        except Missing as error:
            print("missing:", error)
    nu.run(nu.With(kv.memory_navigator(tags=(Space,)), body=changes(id, spec.version)))


if __name__ == "__main__":
    main()
