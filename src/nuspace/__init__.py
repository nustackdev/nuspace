"""nuspace: a space of Pages and Blocks, on nucell.

- ``nuspace.add``: add a Block, a Page or anything else there is a Recipe for.
- ``nuspace.list_recipes``: what there is.
- :mod:`nuspace.page`: Pages and Blocks, and what their Specs and Recipes are written with.
- :mod:`nuspace.cell`: any Cell as a window shows it, without running it.
- :mod:`nuspace.std`: the ones that come with it, and :mod:`nuspace.std.spaces.local`, a space on
  this machine, which is what the ``nuspace`` command runs.
- :mod:`nuspace.web`: the screen.
- :mod:`nuspace.session`: its windows, for the processes of the Pages to draw on.
"""

from nucell.recipe import list_recipes

from .page import add


__all__ = ["add", "list_recipes"]
