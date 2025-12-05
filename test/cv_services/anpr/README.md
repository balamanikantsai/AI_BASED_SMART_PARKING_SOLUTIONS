# ANPR Service Tests

Comprehensive test suite for the Automatic Number Plate Recognition (ANPR) service.

## Test Coverage

### Implementation Tests
- ✅ **SimpleRegexANPR**: Pattern-based plate recognition for mocked/test scenarios
- ✅ **FastALPRANPR**: Real ML-based ANPR using fast_alpr library (optional)

### Test Categories

1. **Image Loading Tests**
   - Verify test image exists and can be loaded
   - Validate image format (PNG/JPEG)

2. **SimpleRegexANPR Tests**
   - Import and initialization
   - Pattern matching with embedded plate text
   - Fallback mechanism for unrecognizable input
   - Real image handling
   - Result structure validation

3. **FastALPRANPR Tests**
   - Import and initialization (gracefully handles missing dependency)
   - Real image plate detection
   - Bounding box extraction

4. **Interface Compliance Tests**
   - Verify both implementations follow `IANPRService` interface
   - Check required methods exist and are callable

5. **Edge Case Tests**
   - Empty bytes handling
   - Multiple plates in text
   - Non-UTF8 binary data
   - Invalid input handling

6. **Integration Tests**
   - Backend API integration pattern
   - Service resolution and fallback

7. **Performance Tests**
   - Response time benchmarks
   - Throughput measurements

## Test Data

### Required Test Image
- **Path**: `test/testdata/cv_services/anpr/car.png`
- **Expected Plate**: `UP32NN7654`
- **Format**: PNG or JPEG
- **Purpose**: Real-world ANPR testing

## Running Tests

### Run All Tests
```bash
python test/cv_services/anpr/test_anpr_implementation.py
```

### Run Specific Test Category
```python
from test.cv_services.anpr.test_anpr_implementation import ANPRTestSuite

suite = ANPRTestSuite()
suite.test_simple_regex_anpr_with_real_image()
```

## Test Requirements

### Required Dependencies
- Python 3.8+
- PIL (Pillow) - for image loading
- numpy - for image array conversion

### Optional Dependencies
- `fast_alpr` - For FastALPRANPR tests (tests will skip if not installed)

### Install Dependencies
```bash
pip install pillow numpy

# Optional: For FastALPRANPR
pip install fast_alpr
```

## Expected Output

### Success Case
```
======================================================================
              TESTING: ANPR Service Implementation
======================================================================

Image Loading Tests...
✓ PASS: Test image exists (123456 bytes)
✓ PASS: Image loads as bytes (123456 bytes)

SimpleRegexANPR Tests...
✓ PASS: SimpleRegexANPR imports successfully
✓ PASS: SimpleRegexANPR initialization
✓ PASS: SimpleRegexANPR with embedded plate text
✓ PASS: SimpleRegexANPR fallback mechanism
✓ PASS: SimpleRegexANPR with real image (returned: UP32NN7654)
✓ PASS: ANPRResult structure validation

...

======================================================================
                             TEST SUMMARY
======================================================================

  Total Tests: 20
  Passed: 20
  Failed: 0

======================================================================

✓ ALL TESTS PASSED! (20/20)
```

## Implementation Details

### SimpleRegexANPR
- **Pattern**: Indian plate format `[A-Z]{2}\d{2}[A-Z]{1,2}\d{3,4}`
- **Confidence**: 0.7 for pattern match, 0.3 for fallback
- **Use Case**: Mock/test scenarios, embedded plate text
- **Performance**: < 1ms per call

### FastALPRANPR
- **Model**: YOLO v9 detector + CCT OCR model
- **Confidence**: Actual OCR confidence (0.0-1.0)
- **Use Case**: Real-world production ANPR
- **Features**: Bounding box extraction, multi-plate detection
- **Performance**: ~50-200ms per call (GPU dependent)

## Interface Specification

### IANPRService
```python
class IANPRService(ABC):
    @abstractmethod
    def recognize_plate(self, image_bytes: bytes) -> ANPRResult:
        """Recognize license plate from image bytes"""
        pass
```

### ANPRResult
```python
@dataclass
class ANPRResult:
    plate_text: str                              # Detected plate number
    confidence: float                            # Confidence score (0.0-1.0)
    bbox: Optional[Tuple[int, int, int, int]]   # Bounding box (x, y, w, h)
```

## Integration with Backend API

The ANPR service is used in `services/backend_api/app/main.py`:

```python
# Try to use registered service
from cv_services.anpr.interfaces import IANPRService
anpr_service = get_service(IANPRService)
result = anpr_service.recognize_plate(image_bytes)

# Fallback to SimpleRegexANPR
from cv_services.anpr.implementation import SimpleRegexANPR
fallback_anpr = SimpleRegexANPR()
result = fallback_anpr.recognize_plate(image_bytes)
```

## Test Status

| Test Category | Status | Count |
|--------------|--------|-------|
| Image Loading | ✅ | 2 |
| SimpleRegexANPR | ✅ | 6 |
| FastALPRANPR | ⚠️ Optional | 3 |
| Interface Compliance | ✅ | 1 |
| Edge Cases | ✅ | 3 |
| Integration | ✅ | 1 |
| Performance | ✅ | 1 |
| **Total** | **✅** | **17+** |

## Notes

- FastALPRANPR tests will gracefully skip if `fast_alpr` is not installed
- SimpleRegexANPR is the primary implementation for testing and development
- Real production deployments should use FastALPRANPR or similar ML-based solution
- Test image (`car.png`) should contain a clear view of plate number `UP32NN7654`

## Future Enhancements

- [ ] Add batch processing tests
- [ ] Add multi-plate detection tests
- [ ] Add performance benchmarks for FastALPRANPR
- [ ] Add image quality validation tests
- [ ] Add plate format validation tests (Indian vs International)
- [ ] Add test image generation scripts
