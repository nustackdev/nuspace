"""What runs in web's own process: the server, its arms, nav and the host half of the session pipe.

- :mod:`.driver`: web's init and its whole life as one term.
- :mod:`.device`: the server and one arm per browser tab, the sidebar,
  viewer and desks feeds under it. It pulls in the web server (starlette),
  so the driver imports it only when built.
- :mod:`.nav`: the driver running what the panes show.
- :mod:`.sessions`: every live connection on one socket, for workers to draw on.

Nothing outside this package imports it at module scope: a kernel carrier
never loads it (:mod:`nuspace.web.tab`).
"""
