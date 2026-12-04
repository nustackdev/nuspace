"""``nuspace.system.supervisor``: the system plane that restarts planes whose runs end, at ``/.supervisor``.

- ops: :func:`supervise`, :func:`unsupervise`, over a policy per plane (:class:`Policy`).
- :mod:`.plane`: the plane's cell, its driver and its install tree.
"""

from .ops import supervise, unsupervise
from .plane import BACKOFF_CAP, BACKOFF_START, BY, CELL, driver, install
from .shapes import (
    ALWAYS,
    NAME,
    ON_FAILURE,
    PATH,
    POLICIES,
    Policy,
    Supervised,
    plane_id,
    supervised,
    supervised_of,
)


__all__ = [
    "ALWAYS",
    "BACKOFF_CAP",
    "BACKOFF_START",
    "BY",
    "CELL",
    "NAME",
    "ON_FAILURE",
    "PATH",
    "POLICIES",
    "Policy",
    "Supervised",
    "driver",
    "install",
    "plane_id",
    "supervise",
    "supervised",
    "supervised_of",
    "unsupervise",
]
