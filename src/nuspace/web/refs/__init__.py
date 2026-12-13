"""The refs nuspace mounts on a browser tab: protocol only, one module a ref.

- :mod:`.shell`: the top of the tree, :class:`~.shell.Shell`, and its boot.
- :mod:`.sidebar`, :mod:`.desks`, :mod:`.toast`: each region's node, what it
  says and what it hears.
- :mod:`.viewer`: the viewer and its panes.
- :mod:`._base`: the mark every one of them carries and the two halves
  idiom they are spelled in.

Imports only ``nu``, ``nustd.ui`` and its own modules: never an op, a
driver or the device. Safe for a worker to import.
"""
