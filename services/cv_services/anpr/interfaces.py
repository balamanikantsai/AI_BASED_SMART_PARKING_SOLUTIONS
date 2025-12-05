from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional, Tuple


@dataclass
class ANPRResult:
    """Recognition result for number plate detection/OCR.

    Attributes:
        plate_text: The recognized license plate text (normalized, uppercase, no spaces).
        confidence: Confidence score in [0,1]. This is heuristic for simple implementations.
        bbox: Optional bounding box of detected plate as (x, y, w, h), if available.
    """
    plate_text: str
    confidence: float
    bbox: Optional[Tuple[int, int, int, int]] = None


class IANPRService(ABC):
    """Interface for Automatic Number Plate Recognition services."""

    @abstractmethod
    def recognize_plate(self, image_bytes: bytes) -> ANPRResult:
        """Recognize the license plate text from an image.

        Args:
            image_bytes: Raw image bytes (JPEG/PNG/etc.).
        Returns:
            ANPRResult with plate_text, confidence, and optional bbox.
        """
        raise NotImplementedError

# Note: Implementations can use ML models, OCR libraries, or simple heuristics.
