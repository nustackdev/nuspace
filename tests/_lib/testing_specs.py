"""The Specs of the package ``testing``. ``testing-0.dist-info`` beside this file makes it one."""

from __future__ import annotations

import nu
from nuspace.spec import Spec


def echo(value=None):
    return nu.Object(value)


def simple(source, tools=()):
    return nu.Dict.of(source=source, tools=len(tools))


SPECS = (
    Spec("echo", "1.2.0", echo),
    Spec("agentic.simple", "0.1.0", simple),
    Spec("twice", "1", echo),
    Spec("twice", "2", simple),
)
