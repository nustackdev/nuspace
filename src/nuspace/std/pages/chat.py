"""The chat: a very long list that is read from its end."""

from __future__ import annotations

from nuspace.page import Page, arrangement, executors, membership, viewport

from ._recipe import page_recipe


__all__ = ["CHAT", "CHAT_RECIPE", "Chat"]


class Chat(Page, arrangement.List, viewport.Virtualize, viewport.Follow, membership.Add):
    """Messages, a Block each. The last ones are in view, and older ones load as somebody scrolls up.

    Only those that are loaded run, and only those near the view are drawn.
    """

    lazy = True
    frame = "bare"
    executor = executors.web.lazy_list()


CHAT = Chat.spec("chat", "0.1.0")

# In no menu: it is for a program that fills it.
CHAT_RECIPE = page_recipe(
    CHAT,
    "A long conversation, a block for each message.",
    title="Chat",
    icon="lucide:messages-square",
)
