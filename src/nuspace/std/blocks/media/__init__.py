"""Media: Blocks over files, which are blobs of the space.

- :mod:`.single`: image, video, audio and file, one that is dropped in each.
- :mod:`.gallery`: many of them.
- :mod:`.camera` and :mod:`.mic`: one that is taken in place.
"""

from ._file import KEPT
from .camera import CAMERA, CAMERA_RECIPE, Shot
from .gallery import GALLERY, GALLERY_RECIPE
from .mic import MIC, MIC_RECIPE
from .single import AUDIO, FILE, IMAGE, VIDEO


__all__ = ["KEPT", "RECIPES", "SPECS", "Shot"]


SPECS = (IMAGE[0], VIDEO[0], AUDIO[0], FILE[0], GALLERY, CAMERA, MIC)

RECIPES = (IMAGE[1], VIDEO[1], AUDIO[1], FILE[1], GALLERY_RECIPE, CAMERA_RECIPE, MIC_RECIPE)
