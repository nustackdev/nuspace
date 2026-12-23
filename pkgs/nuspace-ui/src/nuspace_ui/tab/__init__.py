"""What runs in kernel carriers, for a cell drawing on a browser tab.

- :mod:`.selectors`: the ``.web`` selector, a cell drawing on the tab its run
  was asked from.
- :mod:`.rooting`: where a cell's ui lands, under its slot on the shell.
- :mod:`.session`: the worker's half of the session pipe, one browser
  connection as a worker reaches it.

Imports no web server and nothing of :mod:`nuspace.web.device`: a worker
unpickling a body would otherwise load uvicorn and starlette for a server it
never runs. It uses the shapes, the ui nodes and the ops, nothing more.
"""
