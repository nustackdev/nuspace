"""The web device's own nu interactions: small reads over plain values, kept out of the op and feed files.

- :data:`ErrorType`, :data:`ErrorMessage`: a caught error's type name and
  its message, what a toast says.
- :func:`url`, :data:`Href`: a pane's URL, encoded the way the browser does, plain and as a term.
- :data:`LinkIcon`: a node's icon as a page link takes it, the gricon of its id for none.
- :class:`EventField`: one field off a browser event, strict.

Safe for a worker to import: nothing here pulls in a server.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING
from urllib.parse import quote

import nu
import nustd.ui
from nu.lang import ScalarQuery


if TYPE_CHECKING:
    from collections.abc import Callable

    from nu.lang.runtime import Runtime


__all__ = [
    "CELL_URL",
    "ErrorMessage",
    "ErrorType",
    "EventField",
    "Href",
    "LinkIcon",
    "UrlParts",
    "path_url",
    "seed_of",
    "url",
]


def _exception(error: object) -> BaseException | None:
    """The live exception a ``TryCatch`` bound, when it bound one."""
    held = getattr(error, "exception", None)
    return held if isinstance(held, BaseException) else None


def _error_type(error: object) -> str:
    held = _exception(error)
    return type(held).__name__ if held is not None else "Error"


def _error_message(error: object) -> str:
    held = _exception(error)
    return str(held) if held is not None else str(error)


#: ``ErrorType(err)``: the class name of a caught error, ``Missing``, ``Refused``, ``KeyError``.
ErrorType = nu.host(_error_type, name="ErrorType")

#: ``ErrorMessage(err)``: a caught error's message, as ``str(exc)`` says it.
ErrorMessage = nu.host(_error_message, name="ErrorMessage")


#: Where a cell's URL starts: ``/c/<path>``, or ``/c/~<id>`` for its permalink.
CELL_URL = "/c/"


def url(plane: str, params: Mapping | None = None) -> str:
    """The plain python form of ``web.href``, a permalink ``/c/~<id>``, for rows built outside a term."""
    pairs = params if isinstance(params, Mapping) else {}
    search = nustd.ui.encode_query(dict(pairs))
    # encodeURIComponent's set, so an id reads the same on both sides.
    path = CELL_URL + "~" + quote(str(plane), safe="!*'()")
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


def _url_parts(path: object) -> list:
    """A ``/c/`` URL's path, without the prefix and query, as ``[start, *names]``. Pure.

    ``start`` is the id after ``~`` for a permalink, else ``root``. Names
    are percent-decoded. ``[]`` when it spells no cell path.
    """
    from urllib.parse import unquote

    text = str(path or "").partition("?")[0]
    text = text.removeprefix(CELL_URL.rstrip("/")).strip("/")
    parts = [unquote(p) for p in text.split("/") if p]
    if parts and parts[0].startswith("~"):
        head = parts[0][1:]
        return [head, *parts[1:]] if head else []
    return ["root", *parts]


#: ``UrlParts(path)``: :func:`_url_parts` as a term.
UrlParts = nu.host(_url_parts, name="UrlParts")


#: ``Href(plane, params)``: :func:`url` as a term. ``/c/~<id>``, or ``/c/~<id>?<params>``;
#: a None param drops its key.
Href = nu.host(url, name="Href")


def seed_of(id: str) -> str:
    """The gricon seed of an id: its last ``-`` or ``_`` segment, the whole id when that is empty. The UI's ``seedOf``."""
    cut = max(id.rfind("-"), id.rfind("_"))
    return id[cut + 1 :] or id


def _link_icon(icon: object, id: object) -> str:
    # A page link draws all three schemes: the node's own icon, a bare one read
    # as lucide, or with none the gricon of its id, as the sidebar draws it.
    text = "" if icon is None else str(icon)
    if text:
        return text if ":" in text else f"lucide:{text}"
    return f"gricon:{seed_of('' if id is None else str(id))}"


#: ``LinkIcon(icon, id)``: a node's icon as a page link takes it, a full scheme string.
LinkIcon = nu.host(_link_icon, name="LinkIcon")


# --- Events ----------------------------------------------------------------------------


def _ids(held: object) -> bool:
    return isinstance(held, list) and all(isinstance(i, str) for i in held)


#: What :class:`EventField` checks a field against: a test and what it says.
_KINDS: dict[str, tuple[Callable[[object], bool], str]] = {
    "str": (lambda v: isinstance(v, str), "a string"),
    "bool": (lambda v: isinstance(v, bool), "a bool"),
    "dict": (lambda v: isinstance(v, dict), "a dict"),
    "ids": (_ids, "a list of ids"),
    "dicts": (
        lambda v: isinstance(v, list) and all(isinstance(i, dict) for i in v),
        "a list of dicts",
    ),
    # An anchor may be left out: it reads "", the end.
    "anchor": (lambda v: v is None or isinstance(v, str), "an id"),
}


class EventField(ScalarQuery):
    """One field off a browser event, strict: present and of the kind asked, or a raise.

    A malformed event never runs an op on a guess: its guard toasts the
    raise like any other failure.

    Args:
        row: The event.
        field: The field's name.
        kind: ``"str"``, ``"bool"``, ``"dict"``, ``"dicts"`` (a list of
            dicts), ``"ids"`` (a list of strings) or ``"anchor"`` (a
            string, or absent for ``""``).

    Raises:
        ValueError: The field is absent or of another kind. At build, a
            kind none of these.
    """

    def __init__(self, row: nu.Nu, field: str, kind: str) -> None:
        if kind not in _KINDS:
            msg = f"EventField kind {kind!r} is none of {sorted(_KINDS)}"
            raise ValueError(msg)
        super().__init__(row)
        self.field = field
        self.kind = kind

    def _read(self, row: object) -> object:
        field, kind = self.field, self.kind
        test, what = _KINDS[kind]
        held = row.get(field) if isinstance(row, Mapping) else None
        if not test(held):
            msg = f"malformed event: {field!r} must be {what}, got {held!r}"
            raise ValueError(msg)
        if kind == "anchor":
            return held or ""
        return list(held) if isinstance(held, list) else held

    def _compile(self, nid: int, children: tuple[Callable, ...]) -> Callable:
        (row,) = children

        def thunk(rt: Runtime) -> object:
            return self._read(row(rt))

        return thunk

    def _acompile(self, nid: int, children: tuple[Callable, ...]) -> Callable:
        (row,) = children

        async def athunk(rt: Runtime) -> object:
            return self._read(await row(rt))

        return athunk
