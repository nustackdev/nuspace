"""Viewport: a Page on the screen, how far it is scrolled and how big it is.

- :class:`Scroll` (:mod:`.scroll`): the program reads the scroll and drives it.
- :class:`Screen` (:mod:`.screen`): the program reads the size.
- :class:`Follow` (:mod:`.follow`): the end stays in view as the Page grows.
- :class:`Virtualize` (:mod:`.virtualize`): only the Blocks near the view are drawn.
- :class:`Viewport` (:mod:`.base`): what they share.
- :class:`ViewportRef` (:mod:`.ref`): what the browser says of it, and is told.

Pixels stay in the browser. A line may have any of them, and none needs another.
"""

from .base import Viewport
from .follow import Follow
from .ref import ViewportRef
from .screen import Screen
from .scroll import Scroll
from .virtualize import Virtualize


__all__ = ["Follow", "Screen", "Scroll", "Viewport", "ViewportRef", "Virtualize"]
