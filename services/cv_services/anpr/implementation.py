from __future__ import annotations

import io
import re
from typing import Optional

try:
    from PIL import Image  # type: ignore
except ImportError:
    Image = None

try:
    import numpy as np  # type: ignore
except ImportError:
    np = None

try:
    from fast_alpr import ALPR  # type: ignore
except ImportError:
    ALPR = None

from .interfaces import IANPRService, ANPRResult


class FastALPRANPR(IANPRService):
    """ANPR implementation using fast_alpr (detector + OCR models).

    This wraps the sample usage provided and adapts it to the interface which
    accepts raw image bytes. It converts bytes to a NumPy RGB array and calls
    ALPR.predict, then maps the result to ANPRResult.

    Requirements:
      - fast_alpr
      - pillow (PIL)
      - numpy
    
    Use:
        This class is used to perform Automatic Number Plate Recognition (ANPR) 
        on vehicle images. It detects license plates in images and extracts the 
        text using OCR (Optical Character Recognition).
    
    Typical Usage:
        anpr = FastALPRANPR()
        with open("car.jpg", "rb") as f:
            image_bytes = f.read()
        result = anpr.recognize_plate(image_bytes)
        print(f"Plate: {result.plate_text}, Confidence: {result.confidence}")
    """

    def __init__(
        self,
        detector_model: str = "yolo-v9-t-384-license-plate-end2end",
        ocr_model: str = "cct-xs-v1-global-model",
    ) -> None:
        """
        Initialize the FastALPR ANPR engine with specified models.
        
        Use:
            Sets up the ANPR pipeline by loading the detection and OCR models.
            This constructor should be called once per instance to avoid 
            reloading models multiple times.
        
        Inputs:
            detector_model (str): Name of the YOLO model used for license plate detection.
                                 Default: "yolo-v9-t-384-license-plate-end2end"
            ocr_model (str): Name of the OCR model used for text recognition.
                            Default: "cct-xs-v1-global-model"
        
        Outputs:
            None - Initializes the internal _alpr engine.
        
        Raises:
            RuntimeError: If fast_alpr library is not installed.
        
        Example:
            # Use default models
            anpr = FastALPRANPR()
            
            # Use custom models
            anpr = FastALPRANPR(
                detector_model="custom-detector",
                ocr_model="custom-ocr"
            )
        """
        if ALPR is None:
            raise RuntimeError(
                "fast_alpr is not installed. Please install it to use FastALPRANPR."
            )
        # Initialize the ALPR engine once per instance
        self._alpr = ALPR(detector_model=detector_model, ocr_model=ocr_model)

    def recognize_plate(self, image_bytes: bytes) -> ANPRResult:
        """
        Recognize license plate text from a vehicle image.
        
        Use:
            This is the main function for license plate recognition. It processes
            an image (provided as bytes), detects license plates, performs OCR,
            and returns the recognized text along with confidence score and 
            bounding box coordinates.
        
        Inputs:
            image_bytes (bytes): Raw image data in bytes format (JPEG, PNG, etc.).
                                Can be obtained from reading a file in binary mode
                                or from a camera/video stream encoded as bytes.
        
        Outputs:
            ANPRResult: An object containing:
                - plate_text (str): The recognized license plate text, uppercase,
                                   with spaces removed. Empty string if no plate found.
                - confidence (float): OCR confidence score (0.0 to 1.0).
                                     0.0 if no plate detected.
                - bbox (Optional[tuple]): Bounding box of the detected plate as
                                         (x, y, width, height) in pixels.
                                         None if no plate detected or bbox unavailable.
        
        Raises:
            RuntimeError: If required dependencies (Pillow, numpy) are not installed.
        
        Processing Steps:
            1. Convert image bytes to PIL Image object
            2. Convert PIL Image to numpy RGB array
            3. Run ALPR prediction to detect plates and perform OCR
            4. Select the result with highest OCR confidence
            5. Clean and format the plate text (uppercase, no spaces)
            6. Extract bounding box coordinates if available
            7. Return structured ANPRResult
        
        Example:
            anpr = FastALPRANPR()
            
            # From file
            with open("vehicle.jpg", "rb") as f:
                result = anpr.recognize_plate(f.read())
            
            # From OpenCV/camera (encoded as JPEG)
            import cv2
            frame = cv2.imread("car.jpg")
            _, buffer = cv2.imencode('.jpg', frame)
            result = anpr.recognize_plate(buffer.tobytes())
            
            print(f"Plate Number: {result.plate_text}")
            print(f"Confidence: {result.confidence:.2%}")
            if result.bbox:
                x, y, w, h = result.bbox
                print(f"Location: ({x}, {y}), Size: {w}x{h}")
        """
        if Image is None or np is None:
            raise RuntimeError(
                "Pillow and numpy are required for FastALPRANPR."
            )

        # Convert bytes to RGB numpy array
        image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        np_img = np.asarray(image)

        # Run prediction
        results = self._alpr.predict(np_img)
        if not results:
            # No plate found
            return ANPRResult(plate_text="", confidence=0.0)

        # Choose best by OCR confidence if present
        def _conf(r) -> float:
            try:
                return float(getattr(r.ocr, "confidence", 0.0))
            except Exception:
                return 0.0

        best = max(results, key=_conf)
        raw_text = getattr(best.ocr, "text", "") or ""
        text = raw_text.upper().replace(" ", "")
        conf = _conf(best)

        # Extract bbox if available: convert (x1,y1,x2,y2) -> (x,y,w,h)
        bbox = None
        try:
            bb = getattr(getattr(best, "detection", None), "bounding_box", None)
            if bb is not None:
                x1 = int(getattr(bb, "x1", 0))
                y1 = int(getattr(bb, "y1", 0))
                x2 = int(getattr(bb, "x2", 0))
                y2 = int(getattr(bb, "y2", 0))
                bbox = (x1, y1, max(0, x2 - x1), max(0, y2 - y1))
        except Exception:
            bbox = None

        return ANPRResult(plate_text=text, confidence=conf, bbox=bbox)


class SimpleRegexANPR(IANPRService):
    """Simple regex-based ANPR for testing/development (no ML dependencies).
    
    This is a stub implementation that doesn't perform actual plate recognition.
    It's useful for testing when you don't have fast_alpr installed or want
    to avoid the overhead of ML model loading.
    
    The recognize_plate method returns a mock result for testing purposes.
    """
    
    def __init__(self):
        """Initialize the simple regex ANPR (no dependencies needed)."""
        pass
    
    def recognize_plate(self, image_bytes: bytes) -> ANPRResult:
        """Mock plate recognition - returns a test plate number.
        
        Args:
            image_bytes: Raw image bytes (ignored in this stub)
            
        Returns:
            ANPRResult with a mock plate "TEST1234" and 0.95 confidence
        """
        # This is a stub - in a real implementation, you would:
        # 1. Decode the image
        # 2. Use OCR to extract text
        # 3. Apply regex patterns to find plate numbers
        
        # For testing, return a mock result
        return ANPRResult(
            plate_text="TEST1234",
            confidence=0.95,
            bbox=None
        )
