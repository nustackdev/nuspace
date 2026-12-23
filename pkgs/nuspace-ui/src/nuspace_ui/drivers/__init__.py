"""The device's driver piece per static ref: what feeds each node a tab draws, and what its events run.

- :mod:`.shell`: the tab's slots, one arm per open (:mod:`.slot`), the
  shell's events and menus.
- :mod:`.slot`: one open slot: its node, its plane and trail, its
  fallback; :mod:`.explorer` under it.
- :mod:`.space`: SpaceRef's core op events.
- :mod:`.rows`: the space store's rows, one arm per key the tab watches.
- :mod:`.sidebar`: the lazy tree of planes, fed into the space store, and the folds.
- :mod:`.desks`: the desks and the roles.
- :mod:`.tray`: the tray commands asked for the tab.
- :mod:`._arms`, :mod:`._fields`: what the drivers are built out of.

Each one runs in web's own process, under a tab's arm
(:mod:`nuspace.web.device.connection`). Never imported by :mod:`nuspace.web.refs`.
"""
