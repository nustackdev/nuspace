"""Media: Blocks over files, which are blobs of the space.

- :mod:`.single`: image, video, audio and file, one that is dropped in each.
- :mod:`.gallery`: many of them.
- :mod:`.camera` and :mod:`.mic`: one that is taken in place.
"""

from ._file import KEPT
from .camera import CAMERA, CAMERA_RECIPE, Shot
from .gallery import GALLERY, GALLERY_RECIPE
from .mic import MIC, MIC_RECIPE
from .single import (
    AUDIO,
    AUDIO_RECIPE,
    FILE,
    FILE_RECIPE,
    IMAGE,
    IMAGE_RECIPE,
    VIDEO,
    VIDEO_RECIPE,
)


__all__ = ["KEPT", "RECIPES", "SPECS", "Shot"]


SPECS = (IMAGE, VIDEO, AUDIO, FILE, GALLERY, CAMERA, MIC)

RECIPES = (
    IMAGE_RECIPE,
    VIDEO_RECIPE,
    AUDIO_RECIPE,
    FILE_RECIPE,
    GALLERY_RECIPE,
    CAMERA_RECIPE,
    MIC_RECIPE,
)
