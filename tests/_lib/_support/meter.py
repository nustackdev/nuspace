"""A read meter for benches: storage gets and scans counted in process. Never used by tests.

Patches the read methods of virtuals' sqlite and mem storage contexts, so
every store bound in this process is counted, whatever reads it.
"""

from __future__ import annotations

import functools
from typing import Any


__all__ = ["METER", "Meter"]


class Meter:
    """Counts storage reads: ``gets`` (point reads) and ``scans`` (range opens)."""

    def __init__(self) -> None:
        self.gets = 0
        self.scans = 0
        self._installed = False

    @property
    def reads(self) -> int:
        return self.gets + self.scans

    def install(self) -> Meter:
        """Patch the storage contexts once; later calls do nothing."""
        if self._installed:
            return self
        from virtuals._backends.storages.mem.context import ReadOperationsMixin as Mem
        from virtuals._backends.storages.sqlite.context import ReadOperationsMixin as Sql

        for cls in (Sql, Mem):
            self._wrap(cls, "get", "gets")
            self._wrap(cls, "scan", "scans")
        self._installed = True
        return self

    def _wrap(self, cls: type, name: str, counter: str) -> None:
        original = getattr(cls, name)
        meter = self

        @functools.wraps(original)
        def counted(this: Any, *args: Any, **kwargs: Any) -> Any:
            setattr(meter, counter, getattr(meter, counter) + 1)
            return original(this, *args, **kwargs)

        setattr(cls, name, counted)


#: The process's one meter.
METER = Meter()
