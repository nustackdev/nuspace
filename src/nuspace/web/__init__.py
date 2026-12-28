"""The screen: ``/web`` serves it, and a cell of its own keeps what is open in each window.

- :mod:`.server`: the Spec ``web``, and what the command line tells it.
- :mod:`.tab`: the Spec ``tab``, the program of one window.
- :mod:`.nav`: from an address to an open Page.
- :mod:`.sidebar`: the Pages as far as they are unfolded, and adding one.
- :mod:`.shapes`: what a window keeps.
- :mod:`.refs`: what it draws.
- :mod:`.pipe`: windows for other processes to draw on.
- :mod:`.recipe`: the Recipe ``web``, which a space starts with.
"""

from .recipe import WEB_RECIPE
from .server import WEB, Serving
from .tab import TAB


__all__ = ["TAB", "WEB", "WEB_RECIPE", "Serving"]
