"""Read-only contract for M5 evidence. No factory for new trials or OOS."""
import sys
from .opening_recipe import Parameters, EXECUTION_ASSUMPTION
from .registry import StrategyDefinition
from ..strategy_sizing import SizingSupport

STRATEGY_ID = 'saved_opening_development_v1'
DESCRIPTION = 'Exploratory IS only · M5 fixed opening schedule'


def fixed(parameters):
    # No volume sizing or quantity feedback. The single opportunity is consumed
    # at submission. The target variant has not had a scaling review.
    if parameters.trigger != 'continuation' or parameters.target_ticks != 0:
        return 'No saved scaling declaration for this opening variant.'


def unsupported(parameters):
    return 'No native account admission for this generated strategy. Exploratory fixed IS only.'


def reject(*args, **kwargs):
    raise ValueError('Saved development evidence only. No execution, campaign or OOS authorization.')


validate_instrument = reject
SIZING_SUPPORT = SizingSupport(fixed, unsupported)
DEFINITION = StrategyDefinition(sys.modules[__name__], reject)
