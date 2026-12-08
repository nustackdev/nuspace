"""The frame a browser tab holds and its regions: the nodes the browser draws, and the feeds writing them.

- :mod:`.shell`: the top of the tree, the sidebar and the viewer, the
  toaster (:mod:`.toaster`) and the desks node.
- :mod:`.sidebar`, :mod:`.viewer` (drawing the plane layout, :mod:`nuspace.web.ops.layout`),
  :mod:`.desks`: each region's node, its interactions and its feed.
- :mod:`.strips`: columns side by side, shared by the layout and the desks.
- :mod:`.utils`, :mod:`.interactions`: what the regions are built out of.

Safe for a worker to import: nothing here pulls in a server.
"""
