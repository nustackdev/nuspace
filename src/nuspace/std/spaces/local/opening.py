"""``run`` and ``open``: a space around the Cells, and around a program from elsewhere."""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

import nu
import nucell.run
import nustd.fs as fs
import nustd.kv as kv
from nucell.recipe import use
from nucell.run import Run, Runs, end, rules
from nucell.store import GOING, init_store
from nucell_std.orchestration import keep
from nucell_std.pool import pool
from nucell_std.presets import presets
from nucell_std.sys import init_sys
from nucell_std.sys.ctl import CTL
from nuspace.web import Serving
from nustd.pathlib import Path
from nustd.sys import PROCESS

from .binding import answers, mounted, quiet_stores, served, stores, stores_at
from .layout import ENTRY_POINTS, LOCK, OWN_SPECS, SPACE, SPECS, STORE, STORES, UPLOADS
from .meta import SpaceRefused, check_meta, write_meta


if TYPE_CHECKING:
    from nustd.pathlib import PathLikeArg


__all__ = ["open", "run"]


#: So nucell finds the Specs of the space as those of any package, with ids like ``space.chart``.
_ENTRY_POINTS = """\
[nucell.specs]
space = space:SPECS

[nucell.recipes]
space = space:RECIPES
"""


@nu.host(base=nu.Command, mutates=frozenset({0}))
def _Importable(process: object, directory: str) -> None:  # noqa: N802
    """Have this process import from ``directory``. Workers started later do too."""
    # Last, so nothing in there hides a package.
    if directory not in sys.path:
        sys.path.append(directory)


def _find_own_specs() -> nu.Nu:
    """Have this process find the Specs in ``specs/space.py``, when there is one."""
    written = nu.Str(ENTRY_POINTS.read_text(default="")) == _ENTRY_POINTS
    return nu.IfDo(
        OWN_SPECS.has("file"),
        nu.IfDo(nu.Not(written), ENTRY_POINTS.write_text(_ENTRY_POINTS))
        >> _Importable(PROCESS, SPECS.where()),
    )


def _end_left() -> nu.Nu:
    """End as cancelled what a space that was killed left going. Who holds the lock knows that none of it still goes."""
    return kv.atomic(Runs.by_state(GOING).each(lambda run: end(run, "cancelled")))


def _said(id: nu.Ref) -> nu.Nu:
    """Print why a Run failed. Nobody else would say why ``/web`` doesn't come up."""
    failed = Run.from_id(id)
    path = nu.Fallback(failed.cell.path(), failed.cell)
    return nu.print(
        kv.atomic(path), "failed:", kv.atomic(failed.error.fallback("")), file=nu.STDERR
    )


def run(
    root: PathLikeArg, *, host: nu.StrArg, port: nu.IntArg, open_browser: nu.BoolArg = True
) -> nu.Nu:
    """The space at ``root``, made if missing, with ``ctl`` running all that is to run. It never ends by itself.

    Specs of its own are found from here on, by this process and its workers.

    Args:
        root: Its directory. ``~`` is the home of the user.
        host: Where to serve.
        port: Where to serve, a free one: ``ctl`` would only try a taken one
            again and again.
        open_browser: Open it in the browser once it serves.

    Raises:
        SpaceRefused: An older nuspace made it, or something else that this one can't open.
        FsLocked: It is running already.
    """
    going = nu.ParallelAsync(
        nu.ReactEvery(Runs.on_by_state_change("failed"), _said),
        keep(nucell.run.run(CTL), again="always"),
    )
    serving = nu.let(
        Serving,
        going,
        host=host,
        port=port,
        open_browser=open_browser,
        uploads=UPLOADS.where(),
    )
    space = nu.With(
        served(),
        stores(),
        rules(presets),
        # A worker reads no mount of ours. It gets the root as a value, and mounts it itself.
        pool(nu.Literal(factory=stores_at, root=SPACE.where()), spares=1),
        body=init_store() >> _end_left() >> init_sys() >> use("nuspace.web") >> serving,
    )
    # The workers start with the pool, and look for Specs where this process does by then.
    ready = write_meta() >> STORES.mkdir() >> UPLOADS.remove(tree=True) >> _find_own_specs()
    locked = fs.Lock(LOCK, "space", body=ready >> space)
    return nu.With(mounted(Path.of(root).expanduser(), create=True), body=check_meta() >> locked)


def open(root: PathLikeArg, *, body: nu.Nu) -> nu.Nu:
    """``body`` inside the space at ``root``, running or not, and what it yields.

    ::

        local.open("my-space", body=nuspace.add("nuspace.markdown", page, text="hi"))

    It has the stores, and none of the workers and rules. When the space runs,
    all who watch hear what it changes. When it doesn't, nobody is told, and the
    space finds it the next time it starts. It takes no lock and starts nothing.

    Args:
        root: Its directory. ``~`` is the home of the user.
        body: Any program.

    Raises:
        SpaceRefused: There is no space, or :func:`run` would refuse it.
    """
    path = Path.of(root).expanduser()
    where = SPACE.where()
    nowhere = nu.raise_(SpaceRefused, nu.Str("There is no space at ") + nu.str(path) + ".")
    there = nu.TryCatch(
        nu.With(mounted(path), body=where),
        errors=(FileNotFoundError, NotADirectoryError),
        catch=nowhere,
    )
    checks = check_meta() >> nu.Ensure(
        STORE.exists(), "There is no space at ", where, ".", exc_cls=SpaceRefused
    )
    told, quiet = (nu.With(kept, body=body) for kept in (stores(), quiet_stores()))
    # Picked as a term and then run, as no conditional takes both a body that yields and one that only does.
    inside = nu.mrun(nu.If(answers(), nu.Literal(told), nu.Literal(quiet)))
    return nu.With(mounted(there), body=nu.let(lambda _: inside, _=checks))
