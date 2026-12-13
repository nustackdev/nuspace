"""What runs in web's own process: the server, its arms, nav and the host half of the session pipe.

- :mod:`.driver`: web's init and its whole life as one term.
- :mod:`.server`: the server, the tab sessions, uploads and blobs. It pulls
  in the web server (starlette), so the driver imports it only when built.
- :mod:`.connection`: one arm per browser tab, its slot arm and the drivers
  under it (:mod:`nuspace.web.drivers`).
- :mod:`.nav`: the driver running what the slots show.
- :mod:`.sessions`: every live connection on one socket, for workers to draw on.

Nothing outside this package imports it at module scope: a kernel carrier
never loads it (:mod:`nuspace.web.tab`).
"""
