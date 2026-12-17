"""A host that opens a space, runs planes, says so, and waits to be killed.

For the reap test: run as ``python -m _support.crash_host <data dir> <marker>``.
Once every child Run is live it writes ``<marker>`` (JSON: the run ids and the
pids of the runs' carriers and of every cell) and parks until SIGKILL ends
it, as a crash would.
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

import nuspace
from _support.kernel import PID, Kernel, Tick, live, opened


async def _main(data: str, marker: str) -> None:
    k: Kernel = await opened("nuspace-crash", data=data, spares=0)
    runs, cells = [], []
    for kind in ("async", "mp"):
        p, cs = await k.plane(PID, PID, core=kind)
        runs.append(await k.start(p, by="crash"))
        cells += cs
    rows = [
        await k.run_row(r, lambda x: len(x["cells"]) == 2 and all(live(c) for c in x["cells"]), 30)
        for r in runs
    ]
    pids = [row["carrier"]["pid"] for row in rows]
    for c in cells:
        n = nuspace.Cell.from_id(c).state(Tick).n
        pids.append(await k.until(lambda n=n: k.read(n.fallback(0)), bool, 30))
    Path(marker).write_text(json.dumps({"runs": runs, "pids": pids}))
    await asyncio.Event().wait()


if __name__ == "__main__":
    asyncio.run(_main(sys.argv[1], sys.argv[2]))
