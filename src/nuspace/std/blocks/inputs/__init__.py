"""Inputs: a control each over one value, its own or that of another Block.

They keep it in one of these shapes. Those with the same one can edit one value
together:

- :class:`~nuspace.std.blocks.markdown.Text`: text input and select, and also markdown.
- ``Number``: number input and slider.
- ``Flag``: switch and checkbox.
- ``Date``: date picker.
"""

from ._editor import Bounds, Flag, Number, Target
from .checkbox import CHECKBOX, CHECKBOX_RECIPE
from .date_picker import DATE_PICKER, DATE_PICKER_RECIPE, Date
from .number_input import NUMBER_INPUT, NUMBER_INPUT_RECIPE
from .select import SELECT, SELECT_RECIPE, Choice
from .slider import SLIDER, SLIDER_RECIPE
from .switch import SWITCH, SWITCH_RECIPE
from .text_input import TEXT_INPUT, TEXT_INPUT_RECIPE


__all__ = ["RECIPES", "SPECS", "Bounds", "Choice", "Date", "Flag", "Number", "Target"]


SPECS = (TEXT_INPUT, NUMBER_INPUT, SLIDER, SWITCH, CHECKBOX, SELECT, DATE_PICKER)

RECIPES = (
    TEXT_INPUT_RECIPE,
    NUMBER_INPUT_RECIPE,
    SLIDER_RECIPE,
    SWITCH_RECIPE,
    CHECKBOX_RECIPE,
    SELECT_RECIPE,
    DATE_PICKER_RECIPE,
)
