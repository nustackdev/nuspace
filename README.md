<div align="center">
  <img width="112" alt="nuspace" src="https://nustack.dev/brand/logo-square-512@2x.png" />
  <h1>nuspace</h1>
  <p><b>Your computational space.</b> Human-first. Agent-native.</p>

  [![Python](https://img.shields.io/badge/python-%3E%3D%203.10-blue)](https://pypi.org/project/nuspace/)
  [![PyPI](https://img.shields.io/pypi/v/nuspace?color=yellow)](https://pypi.org/project/nuspace/)
  [![Downloads](https://img.shields.io/pypi/dw/nuspace?color=green)](https://pypi.org/project/nuspace/)
  [![License](https://img.shields.io/badge/license-AGPL%20v3-orange.svg)](https://github.com/nustackdev/nuspace/blob/main/LICENSE.md)

  [![Discord](https://img.shields.io/badge/discord-join-5865F2?logo=discord&logoColor=white)](https://discord.gg/tCa8YE7XVr)
  [![X](https://img.shields.io/twitter/follow/nustackdev?style=social)](https://x.com/nustackdev)

  [Quick start](#quick-start) · [Your own blocks](#your-own-blocks) · [From a script](#from-a-script) · [Community](#community)

</div>

nuspace is a space of live pages, open in your browser. A page is made of blocks, and each block is a small program that keeps its data, runs its logic and draws itself. You write and click, your agents add to the same space in code.

## Quick start

```bash
pip install nuspace && nuspace run
```

Python 3.10 or newer. A browser opens on your space. Add a page with `+`, then type. `/` lists the blocks, `Ctrl+/` (`Cmd+/` on a Mac) all the keys.

- **Pages** nest in each other, and the sidebar shows them as a tree.
- **Blocks** that come with nuspace: prose, a table, inputs and a few examples. The others are yours to write.
- **It's live.** Every window shows the same thing, whoever changed it, and comes back with what was open in it.
- **It's safe to break.** Each open page runs in a process of its own. A block that fails says why, in its place, and the rest goes on.

`nuspace run PATH` opens the space in that directory, and makes one if there is none. Without a path it is the nearest space up from here, else the one in your home directory. All its data is in `.nuspace/` there.

A space of nuspace 0.9 doesn't open in 0.10. It is left as it is, and nuspace tells you how to open it with 0.9.

## Your own blocks

Put a `specs/space.py` in your space. It has the programs of your blocks, as **Specs**, and what the menus offer, as **Recipes**. The programs are written in [nu](https://github.com/nustackdev/nu). This one is a number, and a button that adds one to it:

```python
import nu
import nustd.kv as kv
import nustd.ui as ui
from nucell.recipe import Recipe
from nucell.spec import Spec
from nucell_std.state import state
from nuspace.page import made


class Kept(nu.Shape):
    """What a counter keeps."""

    count = kv.IntRef.slot()


class Line(ui.Row):
    """What it draws, side by side."""

    count = ui.TextRef.slot()
    add = ui.ButtonRef.slot(label="Add one", size="sm")


class View(nu.Shape):
    """Its place on the page."""

    line = Line.slot(gap=3, align="center")


def counter() -> nu.Nu:
    """The program of the Block. It runs for as long as a page with it is open."""
    count, line = state(Kept).count, View.line
    now = kv.atomic(count.fallback(0))
    return ui.boot(line) >> nu.ParallelAsync(
        # Once at the start, and then each time it changes, whoever changed it.
        nu.Reconcile(kv.atomic(count.on_change()), line.count.set(nu.str(now))),
        nu.ReactEvery(line.add.on_click(), lambda _: kv.atomic(count.set(count.fallback(0) + 1))),
    )


COUNTER = Spec("counter", "0.1.0", counter)


def new_counter(start: nu.IntArg = 0) -> nu.Nu:
    """Make one, ready to use."""
    return made(
        "counter",
        cls=["block"],
        spec="space.counter",
        version=COUNTER.version,
        keep=lambda id: kv.atomic(state(Kept, id).count.set(start)),
    )


SPECS = (COUNTER,)

RECIPES = (
    Recipe(
        "counter",
        "A number, and a button that adds one to it.",
        new_counter,
        {"title": "Counter", "icon": "lucide:hash"},
        tags=("block",),
    ),
)
```

It is in this repo, to try from a checkout:

```bash
nuspace run examples/counter
```

Add a page and type `/counter`. After you change `space.py`, start the space again.

## From a script

A script, or an agent, adds pages and blocks as the menus do. The space may be running or not:

```python
import nu
import nuspace
from nucell.store import ROOT
from nuspace.std.spaces import local


def write(ids):
    return nuspace.add("nuspace.markdown", nu.List(ids)[0], text="# Written by a script")


program = nu.let(write, ids=nuspace.add("nuspace.page", ROOT))

nu.run_in_loop(local.open("my-space", body=program))
```

If the space is running, the page shows up in every window at once. `nuspace.list_recipes()` has all there is to add. For the blocks of your own space, like `space.counter`, run the script with `PYTHONPATH=my-space/specs`.

## The stack

- [**nu**](https://github.com/nustackdev/nu): programs of interactions, in Python. With [**nustd**](https://github.com/nustackdev/nu/tree/main/pkgs/nustd), its standard library: storage, ui, workers and more
- [**nucell**](https://github.com/nustackdev/nucell): a reflective system of nu programs
- **nuspace**: pages and blocks on top of it (you are here)

## Community

- [Discord](https://discord.gg/tCa8YE7XVr): ask questions, show your spaces
- [X @nustackdev](https://x.com/nustackdev): releases and work in progress
- [Issues](https://github.com/nustackdev/nuspace/issues): bugs and feature requests

## License

GNU Affero General Public License v3.0. See [LICENSE.md](https://github.com/nustackdev/nuspace/blob/main/LICENSE.md).
