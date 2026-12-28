"""``open_space``: the stores, the workers and the rules around the cells, and ``ctl`` running."""

from __future__ import annotations

from typing import TYPE_CHECKING

import nu
import nustd.fs as fs
import nustd.kv as kv
import nustd.redis.server as redis
from nucell.recipe import use
from nucell.run import Run, Runs, rules, run
from nucell.store import Store, init_store
from nucell_std.orchestration import keep
from nucell_std.pool import pool
from nucell_std.presets import presets
from nucell_std.state import State
from nucell_std.sys import init_sys
from nucell_std.sys.ctl import CTL
from nuspace.web import Serving

from .disk import check_not_old, data_dir, find_own_specs


if TYPE_CHECKING:
    from pathlib import Path


__all__ = ["open_space", "stores"]


#: The data dir of the space that is open.
DATA = fs.FsRef("nuspace.data")


def stores(root: Path) -> nu.With:
    """The two stores of the space at ``root``, for a program of any process while the space is open.

    ::

        nu.With(stores(root), body=nuspace.add("nuspace.markdown", page, text="hi"))
    """
    data = data_dir(root)
    url = redis.url_for(str(data / "redis"))
    return nu.With(
        *(
            kv.sqlite_navigator_redis(
                str(data / f"{name}.db"),
                tags=(tag,),
                redis_url=url,
                channel_prefix=f"nuspace.{name}",
            )
            for name, tag in (("store", Store), ("state", State))
        )
    )


def _said(id: nu.Ref) -> nu.Nu:
    """Print why a Run failed. Nobody else would say why ``/web`` doesn't come up."""
    failed = Run.from_id(id)
    path = nu.Fallback(failed.cell.path(), failed.cell)
    return nu.print(
        kv.atomic(path), "failed:", kv.atomic(failed.error.fallback("")), file=nu.STDERR
    )


def open_space(
    root: Path, *, host: nu.StrArg, port: nu.IntArg, open_browser: nu.BoolArg = True
) -> nu.Nu:
    """The space at ``root``, made if missing, with ``ctl`` running all that is to run. It never ends by itself.

    Specs of its own are found from here on, by this process and its workers.

    Args:
        root: Its directory, absolute.
        host: Where to serve.
        port: Where to serve, a free one: ``ctl`` would only try a taken one
            again and again.
        open_browser: Open it in the browser once it serves.

    Raises:
        OldSpace: It is a space of an older nuspace. Before anything is touched.
        FsLocked: It is open already, when it runs.
    """
    check_not_old(root)
    find_own_specs(root)
    data, shared = str(data_dir(root)), stores(root)
    going = nu.ParallelAsync(
        nu.ReactEvery(Runs.on_by_state_change("failed"), _said), keep(run(CTL), again="always")
    )
    serving = nu.let(Serving, going, host=host, port=port, open_browser=open_browser)
    return nu.With(
        fs.mount(data, tag=DATA),
        fs.Lock(DATA / "lock", "space"),
        redis.server(str(data_dir(root) / "redis")),
        shared,
        rules(presets),
        pool(shared, spares=1),
        body=init_store() >> init_sys() >> use("nuspace.web") >> serving,
    )
