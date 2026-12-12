"""The device's driver piece per static ref: what feeds each node a tab draws, and what its events run.

- :mod:`.shell`: the shell's menus, from the listing.
- :mod:`.sidebar`: the lazy tree of web planes.
- :mod:`.viewer`: one arm per open pane: head, cells, statuses, trail.
- :mod:`.desks`: the desks, the roles and the desk planes' titles.
- :mod:`.toast`: the undo of a delete toast.
- :mod:`._arms`, :mod:`._fields`: what the drivers are built out of.

Each one runs in web's own process, under a tab's arm
(:mod:`nuspace.web.device.connection`). Never imported by :mod:`nuspace.web.refs`.
"""
