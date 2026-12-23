"""The refs nuspace mounts on a browser tab: protocol only, one module a ref.

- :mod:`.shell`: the top of the tree, :class:`~.shell.Shell`, its boot, and
  :class:`~.shell.ShellRef`, the slots' host.
- :mod:`.slot`: one open slot's device data; :mod:`.explorer`, what the
  explorer is handed on it.
- :mod:`.space`: SpaceRef, the core ops and the browser's space store.
- :mod:`.plane`: PlaneRef, the one ref a plane's prog drives, a facet per
  category (arrangement, membership, viewport, view).
- :mod:`.sidebar`, :mod:`.desks`, :mod:`.toast`, :mod:`.tray`: each region's
  node, what it says and what it hears.
- :mod:`.lists`: the insert, remove and clear grammar every ordered list
  of ids on a browser is kept in step by (:class:`~.lists.ListOps`,
  :func:`~.lists.ship_ops`), for any follower that ships one.
- :mod:`._base`: the mark every one of them carries and the two halves
  idiom they are spelled in.

Imports only ``nu``, ``nustd``, its own modules and nuspace's worker safe
shapes and utils: never an op, a driver or the device. Safe for a worker
to import.
"""
