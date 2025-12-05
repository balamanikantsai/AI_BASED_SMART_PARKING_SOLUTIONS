# ANPR Module

This module provides an interface and a minimal implementation for Automatic Number Plate Recognition (ANPR).

## Files
- `interfaces.py` — Defines `IANPRService` and `ANPRResult` dataclasses.
- `implementation.py` — Provides `SimpleRegexANPR`, a heuristic regex-based implementation.
- `service_stub.py` — Legacy stub returning a fixed plate; keep for compatibility.

## Usage

```python
from services.cv_services.anpr.implementation import SimpleRegexANPR

anpr = SimpleRegexANPR()
result = anpr.recognize_plate(b"frame bytes with KA01AB1234 somewhere")
print(result.plate_text, result.confidence)
```

## Notes
- This is not a real CV model. For production, integrate an OCR/cv pipeline (e.g., YOLO/DB-CRNN or OpenALPR/Tesseract) and implement `IANPRService`.
- Normalize outputs (uppercase, no spaces) and return a confidence score.
