"""A password, drawn again whenever its length or its characters change."""

from __future__ import annotations

import secrets
import string

import nu
import nustd.kv as kv
import nustd.ui as ui
from nucell.recipe import Recipe
from nucell.spec import Spec
from nucell_std.state import state
from nuspace.page import made


__all__ = ["PASSWORD", "PASSWORD_RECIPE", "Pass"]


class Pass(nu.Shape):
    """What it keeps: what is asked for, and the password that was drawn last."""

    length = kv.IntRef.slot()
    upper = kv.BoolRef.slot()
    digits = kv.BoolRef.slot()
    symbols = kv.BoolRef.slot()
    password = kv.StrRef.slot()


class Shown(ui.Row):
    """The password, and the button that draws another."""

    password = ui.CodeRef.slot()
    generate = ui.ButtonRef.slot(icon="refresh-cw", tooltip="Generate", variant="secondary")


class Charset(ui.Row):
    """What it is drawn from, beside the small letters."""

    upper = ui.ToggleRef.slot(label="A-Z")
    digits = ui.ToggleRef.slot(label="0-9")
    symbols = ui.ToggleRef.slot(label="!@#")


class Characters(ui.Field):
    """The label over them."""

    charset = Charset.slot(gap=2, wrap=True)


class Body(ui.Column):
    """All it draws."""

    shown = Shown.slot(gap=2, grow={"password": 1})
    length = ui.SliderRef.slot(label="Length", min=8, max=64)
    characters = Characters.slot(label="Characters")


class View(nu.Shape):
    """Its place on the page."""

    body = Body.slot(gap=4)


@nu.host
def _Drawn(length: int, upper: bool, digits: bool, symbols: bool) -> str:  # noqa: N802
    """From the secure source of the system, as it is meant to be used."""
    alphabet = string.ascii_lowercase
    alphabet += string.ascii_uppercase if upper else ""
    alphabet += string.digits if digits else ""
    alphabet += "!@#$%^&*-_=+?" if symbols else ""
    return "".join(secrets.choice(alphabet) for _ in range(length))


def _draw(kept: Pass) -> nu.Nu:
    """A new password, with what is asked for now."""
    return kept.password.set(
        _Drawn(
            kept.length.fallback(20),
            kept.upper.fallback(True),
            kept.digits.fallback(True),
            kept.symbols.fallback(True),
        )
    )


def password() -> nu.Nu:
    """The password and what it is made of, kept live both ways."""
    kept, body = state(Pass), View.body
    charset = body.characters.charset
    controls = (
        (body.length, kept.length, 20),
        (charset.upper, kept.upper, True),
        (charset.digits, kept.digits, True),
        (charset.symbols, kept.symbols, True),
    )

    def show() -> nu.Nu:
        shown = body.shown.password.set(kv.atomic(kept.password.fallback("")))
        for control, slot, default in controls:
            shown = shown >> control.set(kv.atomic(slot.fallback(default)))
        return shown

    def asks(control: ui.Ref, slot: kv.Ref) -> nu.Nu:
        # What is asked for and a password made with it, in one commit.
        return nu.ReactEvery(
            control.on_change(), lambda said: kv.atomic(slot.set(said["value"]) >> _draw(kept))
        )

    return ui.boot(body) >> nu.ParallelAsync(
        nu.ReactEvery(body.shown.generate.on_click(), kv.atomic(_draw(kept))),
        *(asks(control, slot) for control, slot, _ in controls),
        nu.Reconcile(kv.atomic(kept.on_change()), show()),
    )


def _password(
    length: nu.IntArg = 20,
    upper: nu.BoolArg = True,
    digits: nu.BoolArg = True,
    symbols: nu.BoolArg = True,
) -> nu.Nu:
    def keep(id: nu.Ref) -> nu.Nu:
        kept = state(Pass, id)
        asked = kept.length.set(length) >> kept.upper.set(upper)
        asked = asked >> kept.digits.set(digits) >> kept.symbols.set(symbols)
        return kv.atomic(asked >> _draw(kept))

    return made(
        "password", cls=["block"], spec="nuspace.password", version=PASSWORD.version, keep=keep
    )


PASSWORD = Spec("password", "0.1.0", password)

PASSWORD_RECIPE = Recipe(
    "password",
    "A strong password, drawn again whenever its length or characters change.",
    _password,
    {"title": "Password generator", "icon": "lucide:key", "group": "tools", "is_block": True},
)
