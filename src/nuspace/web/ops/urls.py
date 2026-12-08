"""URLs and link icons: a pane's URL, encoded the way the browser does, plain and as a term.

- :func:`url`, :data:`Href`: a plane's permalink ``/c/@<id>``, plain and as a term.
- :func:`path_url`: a cell's URL by its path, what the address bar shows.
- :data:`Unquote`: a URL's path percent-decoded, as a term.
- :data:`LinkIcon`: a node's icon as a page link takes it, the gricon of its id for none.

Small reads over plain values, what :mod:`.conn`'s links are built with.
Safe for a worker to import: nothing here pulls in a server.
"""

from __future__ import annotations

from collections.abc import Mapping
from urllib.parse import quote, unquote

import nu
import nustd.ui


__all__ = [
    "CELL_URL",
    "Href",
    "LinkIcon",
    "Unquote",
    "path_url",
    "seed_of",
    "url",
]


#: Where a cell's URL starts: ``/c/<path>``, or ``/c/@<id>`` for its permalink.
CELL_URL = "/c/"


def url(plane: str, params: Mapping | None = None) -> str:
    """The plain python form of ``web.href``, a permalink ``/c/@<id>``, for rows built outside a term."""
    pairs = params if isinstance(params, Mapping) else {}
    search = nustd.ui.encode_query(dict(pairs))
    # encodeURIComponent's set, so an id reads the same on both sides.
    path = CELL_URL + "@" + quote(str(plane), safe="!*'()")
    return f"{path}?{search}" if search else path


def path_url(path: str, params: Mapping | None = None) -> str:
    """A cell's URL by its path, ``/c/<path>``: each name encoded, the slashes kept. Plain python.

    ``/`` (root) is ``/c/``. What the address bar shows; links use
    :func:`url`, which survives renames.
    """
    pairs = params if isinstance(params, Mapping) else {}
    search = nustd.ui.encode_query(dict(pairs))
    names = [quote(n, safe="!*'()") for n in str(path).strip("/").split("/") if n]
    where = CELL_URL + "/".join(names)
    return f"{where}?{search}" if search else where


#: ``Unquote(text)``: ``text`` percent-decoded, as the browser encoded a URL's path.
Unquote = nu.host(unquote, name="Unquote")


#: ``Href(plane, params)``: :func:`url` as a term. ``/c/@<id>``, or ``/c/@<id>?<params>``;
#: a None param drops its key.
Href = nu.host(url, name="Href")


def seed_of(id: str) -> str:
    """The gricon seed of an id: its last ``-`` or ``_`` segment, the whole id when that is empty. The UI's ``seedOf``."""
    cut = max(id.rfind("-"), id.rfind("_"))
    return id[cut + 1 :] or id


@nu.host
def LinkIcon(icon: object, id: object) -> str:  # noqa: N802
    """``LinkIcon(icon, id)``: a node's icon as a page link takes it, a full scheme string."""
    # A page link draws all three schemes: the node's own icon, a bare one read
    # as lucide, or with none the gricon of its id, as the sidebar draws it.
    text = "" if icon is None else str(icon)
    if text:
        return text if ":" in text else f"lucide:{text}"
    return f"gricon:{seed_of('' if id is None else str(id))}"
