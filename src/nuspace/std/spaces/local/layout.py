"""Where everything lies in a space. Nowhere else names it.

::

    my-space/
    ├── .nuspace/
    │   ├── meta.json       what made it
    │   ├── stores/         all that is kept
    │   │   ├── store.db    the Cells and their Runs
    │   │   ├── state.db    what they keep
    │   │   └── blobs/      images, videos and other files, a file each
    │   └── infra/          what running it needs, nothing to keep
    │       ├── space.lock  held by who runs it
    │       ├── redis/      tells other processes of changes
    │       └── uploads/    files on their way from a window
    └── specs/              only if you make it
        ├── space.py        SPECS and RECIPES
        └── space-0.dist-info/entry_points.txt      written here

Names are relative to the root. The refs read them on :data:`SPACE`, the one
mount there is, which each process binds for itself.
"""

from __future__ import annotations

import nustd.fs as fs


__all__ = [
    "BLOBS",
    "DATA_DIR",
    "ENTRY_POINTS",
    "LOCK",
    "META",
    "META_FILE",
    "OLD",
    "OWN_SPECS",
    "REDIS",
    "SPACE",
    "SPECS",
    "STATE",
    "STORE",
    "STORES",
    "STORE_FILE",
    "UPLOADS",
]


#: The mount of the root.
SPACE = fs.FsRef("nuspace.local")

DATA_DIR = ".nuspace"
META_FILE = f"{DATA_DIR}/meta.json"
STORES_DIR = f"{DATA_DIR}/stores"
STORE_FILE = f"{STORES_DIR}/store.db"
INFRA_DIR = f"{DATA_DIR}/infra"

#: What only a space of an older nuspace has. Its meta file has the name of ours.
OLD = (f"{DATA_DIR}/store", f"{DATA_DIR}/kernel.sqlite")

META = SPACE / META_FILE
STORES = SPACE / STORES_DIR
STORE = SPACE / STORE_FILE
STATE = SPACE / f"{STORES_DIR}/state.db"
BLOBS = SPACE / f"{STORES_DIR}/blobs"
LOCK = SPACE / f"{INFRA_DIR}/space.lock"
REDIS = SPACE / f"{INFRA_DIR}/redis"
UPLOADS = SPACE / f"{INFRA_DIR}/uploads"

#: The directory with the Specs of the space, the module in it, and what makes it a package.
SPECS = SPACE / "specs"
OWN_SPECS = SPACE / "specs/space.py"
ENTRY_POINTS = SPACE / "specs/space-0.dist-info/entry_points.txt"
