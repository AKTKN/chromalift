"""Native concatenated matching for triangular CSS color codes."""

from ._chromalift import NoFeasiblePairError, __version__
from .decoder import Decoder

__all__ = ["Decoder", "NoFeasiblePairError", "__version__"]
