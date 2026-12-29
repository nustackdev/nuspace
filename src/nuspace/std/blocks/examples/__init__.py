"""Examples: small programs that show what a Block can do."""

from .converter import CONVERTER, CONVERTER_RECIPE, Convert
from .password import PASSWORD, PASSWORD_RECIPE, Pass
from .ticker import TICKER, TICKER_RECIPE, Tick


__all__ = ["RECIPES", "SPECS", "Convert", "Pass", "Tick"]


SPECS = (TICKER, PASSWORD, CONVERTER)

RECIPES = (TICKER_RECIPE, PASSWORD_RECIPE, CONVERTER_RECIPE)
