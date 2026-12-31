"""Prose: a text that is read and edited in place, kept as markdown."""

from __future__ import annotations

import nu
import nustd.kv as kv
import nustd.ui as ui
from nucell.recipe import Recipe
from nucell.spec import Spec
from nucell_std.state import state
from nuspace.page import made


__all__ = ["MARKDOWN", "MARKDOWN_RECIPE", "Text"]


class Text(nu.Shape):
    """What it keeps."""

    #: The markdown.
    text = kv.StrRef.slot()


def markdown() -> nu.Nu:
    """The editor over the text, kept live both ways."""
    text, shown = state(Text).text, ui.MarkdownRef("text")
    written = kv.atomic(text.fallback(""))

    def keep(said: nu.Ref) -> nu.Nu:
        def newer(seen: nu.Ref) -> nu.Nu:
            return nu.IfDo(nu.Str(seen) != said["value"], kv.atomic(text.set(seen)))

        # Tells the editor that its text is stored. Joining and splitting wait for that.
        read = nu.let(newer, seen=nu.Str(shown))
        # The window may be gone by then, as it saves on its way out.
        read = nu.TryCatch(read, errors=ConnectionError, catch=nu.Noop())
        return kv.atomic(text.set(nu.Str(said["value"]))) >> read

    # First what is kept, then for another window or a program. What was typed here comes back as it is.
    # Open for typing only after the text, as the editor may be typed into, or handed a text, at once.
    show = shown.set(written) >> shown.set_readonly(False)
    return nu.ParallelAsync(
        nu.ReactEvery(shown.on_change(), keep),
        nu.ReactEvery(shown.on_submit(), keep),
        nu.Reconcile(kv.atomic(text.on_change()), show),
    )


def _markdown(text: nu.StrArg = "") -> nu.Nu:
    return made(
        "markdown",
        cls=["block", "prose"],
        spec="nuspace.markdown",
        version=MARKDOWN.version,
        keep=lambda id: kv.atomic(state(Text, id).text.set(text)),
    )


MARKDOWN = Spec("markdown", "0.1.0", markdown)

MARKDOWN_RECIPE = Recipe(
    "markdown",
    "Text a person reads and edits, kept as markdown.",
    _markdown,
    {"title": "Prose", "icon": "lucide:type", "writes": "prose", "group": "text", "is_block": True},
)
