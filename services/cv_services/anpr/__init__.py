from .interfaces import IANPRService, ANPRResult
from .implementation import SimpleRegexANPR, FastALPRANPR

__all__ = [
    "IANPRService",
    "ANPRResult",
    "SimpleRegexANPR",
    "FastALPRANPR",
]
