"""Entities: kinds of items that Blocks keep, found by what they are and not by where.

- :mod:`.files`: ``File``, ``Image``, ``Video`` and ``Audio``, each a blob with its name and type.
- :mod:`.surface`: how such a file is shown, and how one is taken in.
"""

from .files import Audio, File, Image, Seen, Video


__all__ = ["Audio", "File", "Image", "Seen", "Video"]
