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

        # The read after it tells the editor that its text is stored. Joining and splitting wait for that.
        return kv.atomic(text.set(nu.Str(said["value"]))) >> nu.let(newer, seen=nu.Str(shown))

    return (
        shown.set(written)
        >> shown.set_readonly(False)
        >> nu.ParallelAsync(
            nu.ReactEvery(shown.on_change(), keep),
            nu.ReactEvery(shown.on_submit(), keep),
            # Another window, or a program. What was typed here comes back as it is, and changes nothing.
            nu.Reconcile(kv.atomic(text.on_change()), shown.set(written)),
        )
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
    {"title": "Prose", "icon": "lucide:type", "menu": "block", "writes": "prose"},
)
