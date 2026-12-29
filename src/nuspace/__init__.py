"""nuspace: a space of Pages and Blocks, on nucell.

- ``nuspace.add``: add a Block, a Page or anything else there is a Recipe for.
- ``nuspace.list_recipes``: what there is.
- :mod:`nuspace.page`: Pages and Blocks, and what their Specs and Recipes are written with.
- :mod:`nuspace.std`: the ones that come with it.
- :mod:`nuspace.web`: the screen.
- :mod:`nuspace.session`: its windows, for the processes of the Pages to draw on.
- :mod:`nuspace.space`: opening one, which is what the ``nuspace`` command does.
"""

from nucell.recipe import list_recipes

from .page import add


__all__ = ["add", "list_recipes"]
