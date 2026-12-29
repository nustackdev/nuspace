"""``meta.json``: which assembly made a space, in which format, and when."""

from __future__ import annotations

import shlex

import nu
import nustd.json as json
from nustd.datetime import datetime, timezone

from .layout import META, OLD, SPACE


__all__ = ["SpaceRefused", "check_meta", "write_meta"]


ASSEMBLY = "nuspace.local"
FORMAT = 1


class SpaceRefused(Exception):  # noqa: N818 - a state, not an error kind
    """This nuspace can't open what is there. Nothing in it was changed."""


_Quoted = nu.host(shlex.quote, name="Quoted")


def check_meta() -> nu.Nu:
    """Refuse a space that isn't ours to open. One with no meta file passes, if it isn't an old one."""
    root = SPACE.where()

    def checked(read: nu.Ref) -> nu.Nu:
        assembly = nu.Object(nu.Dict(read).get_item("assembly", None))
        format = nu.Object(nu.Dict(read).get_item("format", None))
        return (
            # nuspace 0.9 has a meta file too, by the name "local" and without a format.
            nu.Reject(
                nu.Or(
                    *(SPACE.has(name) for name in OLD),
                    nu.And(assembly == "local", format.is_(None)),
                ),
                *(root, " is a space of an older nuspace, which this version can't open."),
                *(" Nothing was changed. Open it with: uvx nuspace@0.9.2 run ", _Quoted(root)),
                exc_cls=SpaceRefused,
            )
            >> nu.Reject(
                assembly.is_(None),
                *(META.where(), " can't be read, so ", root, " was not opened."),
                " Nothing was changed.",
                exc_cls=SpaceRefused,
            )
            >> nu.Ensure(
                assembly == ASSEMBLY,
                *(root, " is a space of ", assembly, ", which has to open it itself."),
                " Nothing was changed.",
                exc_cls=SpaceRefused,
            )
            >> nu.Ensure(
                format == FORMAT,
                *(root, " has the format ", format, ", and this nuspace opens only ", FORMAT, "."),
                " Nothing was changed.",
                exc_cls=SpaceRefused,
            )
        )

    missing = json.dumps(nu.Dict.of(assembly=ASSEMBLY, format=FORMAT))
    read = nu.TryCatch(json.loads(META.read_text(default=missing)), errors=ValueError, catch={})
    return nu.let(
        lambda read: nu.let(checked, read=nu.If(nu.IsInstance(read, dict), read, {})), read=read
    )


def write_meta() -> nu.Nu:
    """Write the meta file where there is none: in a new space, or one from before it had any."""
    now = datetime.now(timezone.utc()).replace(microsecond=0).isoformat()
    meta = nu.Dict.of(assembly=ASSEMBLY, format=FORMAT, made_at=now)
    return nu.IfDo(nu.Not(META.exists()), META.write_text(json.dumps(meta) + "\n"))
