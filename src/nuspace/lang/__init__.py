"""The small languages cells are written in: slugs, paths and selectors.

- :mod:`.slug`: the words, what names and ids are made of.
- :mod:`.name`: makes new ones. The only module here that needs nu, so import it by itself.
- :mod:`.path`: text that leads to one cell.
- :mod:`.selector`: text that finds many.
"""

from .path import UP, Path, parse_path
from .selector import parse_selector
from .slug import is_attribute_name, is_slug, is_spec_id, is_spec_name


__all__ = [
    "UP",
    "Path",
    "is_attribute_name",
    "is_slug",
    "is_spec_id",
    "is_spec_name",
    "parse_path",
    "parse_selector",
]
