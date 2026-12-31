"""The screen: ``/web`` serves it, and a Cell of its own keeps what is open in each window.

- :mod:`.server`: the Spec ``web``, and what the command line tells it.
- :mod:`.tab`: the Spec ``tab``, the program of one window.
- :mod:`.opening`: what is open, and what an address names.
- :mod:`.desks`: the desks, which ``/web`` keeps for all windows, and :mod:`.items`, what is on one.
- :mod:`.sidebar`: which Cells are unfolded, and adding a Page.
- :mod:`.shapes`: what a window keeps.
- :mod:`.refs`: what it draws.
- :mod:`.signature`: what the menus say of the body of a Recipe.
- :mod:`.recipe`: the Recipe ``web``, which a space starts with.
"""

from .recipe import WEB_RECIPE
from .server import WEB, Serving
from .tab import TAB


__all__ = ["TAB", "WEB", "WEB_RECIPE", "Serving"]
