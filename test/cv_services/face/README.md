# Face Recognition Service Tests

This directory contains test scripts for the Face Recognition Service implementation.

## Test Structure

```
test/cv_services/face/
├── test_face_implementation.py    # Main test suite
└── README.md                       # This file

test/testdata/cv_services/face/
├── image.png                       # Test image with 3 faces (YOU MUST ADD THIS)
└── generate_test_image.py          # Helper script to create placeholder
```

## Prerequisites

### 1. Install Required Packages

```bash
pip install deepface retinaface opencv-python Pillow
```

### 2. Add Test Image

**IMPORTANT**: You must provide a test image named `image.png` with **exactly 3 faces**.

#### Option A: Use Your Own Image (Recommended)
1. Find or take a photo with 3 people
2. Name it `image.png`
3. Place it in `test/testdata/cv_services/face/`

#### Option B: Download Stock Photo
Search for "three people portrait" on:
- [Unsplash](https://unsplash.com)
- [Pexels](https://pexels.com)
- [Pixabay](https://pixabay.com)

#### Option C: Generate Placeholder (For Structure Testing Only)
```bash
cd test/testdata/cv_services/face
python generate_test_image.py
```
⚠️ **Note**: Placeholder won't work with real face detection. Replace with actual photo!

## Running Tests

### Run All Tests

```bash
# From project root
python test/cv_services/face/test_face_implementation.py
```

### Run Specific Test

```python
import unittest
from test.cv_services.face.test_face_implementation import TestDeepFaceService

# Run single test
suite = unittest.TestLoader().loadTestsFromName(
    'test_face_implementation.TestDeepFaceService.test_05_extract_all_faces'
)
unittest.TextTestRunner(verbosity=2).run(suite)
```

## Test Coverage

The test suite covers these functions from `DeepFaceService`:

### 1. `_bbox_intersects(bbox1, bbox2)` ✓
**Test**: `test_03_bbox_intersects`
- Tests overlapping boxes
- Tests non-overlapping boxes
- Tests edge cases (touching, nested)

### 2. `_get_next_face_number(directory)` ✓
**Test**: `test_04_get_next_face_number`
- Tests empty directory (should return 1)
- Tests with existing files (should return max + 1)
- Tests sequential numbering

### 3. `extract_all_faces(image_bytes)` ✓
**Test**: `test_05_extract_all_faces`
- Loads `image.png` from test data
- Extracts all faces using RetinaFace
- **Asserts exactly 3 faces are detected**
- Validates bounding boxes and face data

### 4. `store_faces_in_region(faces_dict, yolo_bbox, session_id)` ✓
**Test**: `test_06_store_faces_in_region`
- Uses faces from previous test
- Creates YOLO bbox encompassing all faces
- Uses session_id = "-10000"
- Stores faces to filesystem
- Attempts database storage
- **Asserts all 3 faces are stored**

### 5. `_store_face_in_db(session_id, face_id)` ✓
**Test**: `test_07_store_face_in_db`
- Tests database insertion
- Uses session_id = "-10000"
- Handles database unavailability gracefully

## Expected Test Output

```
================================================================================
TEST 1: Image Discovery
================================================================================
✓ Test image found: .../test/testdata/cv_services/face/image.png
✓ File size: 245,678 bytes

================================================================================
TEST 2: Service Initialization
================================================================================
✓ DeepFaceService initialized successfully
✓ Service type: DeepFaceService

================================================================================
TEST 3: Bounding Box Intersection
================================================================================
✓ Test 1 - Overlapping boxes: (10, 20, 110, 120) ∩ (50, 60, 150, 160) = True
✓ Test 2 - Non-overlapping boxes: (10, 20, 110, 120) ∩ (200, 200, 300, 300) = False
✓ Test 3 - Touching boxes: (10, 20, 110, 120) ∩ (110, 120, 210, 220) = False
✓ Test 4 - Nested boxes: (10, 20, 200, 200) ∩ (50, 60, 100, 100) = True
✓ Test 5 - Horizontal overlap: (10, 50, 110, 150) ∩ (60, 50, 160, 150) = True

================================================================================
TEST 4: Face Number Generation
================================================================================
✓ Empty directory: next face number = 1
✓ With existing faces (1, 2, 5): next face number = 6
✓ With existing faces (1, 2, 5, 10): next face number = 11

================================================================================
TEST 5: Extract All Faces (Expected: 3 faces)
================================================================================
Image size: 245,678 bytes

✓ Faces detected: 3

Detected Face Details:
--------------------------------------------------------------------------------
Face 1:
  Bounding Box: (145, 238, 289, 413)
  Size: 144x175 pixels
  Image Data: 12,345 bytes
Face 2:
  Bounding Box: (356, 198, 512, 387)
  Size: 156x189 pixels
  Image Data: 13,456 bytes
Face 3:
  Bounding Box: (567, 265, 698, 421)
  Size: 131x156 pixels
  Image Data: 11,234 bytes

✓ Successfully extracted 3 faces from image

================================================================================
TEST 6: Store Faces in Region
================================================================================
Calculated YOLO Bounding Box:
  Center: (421.5, 309.5)
  Size: 553.0x223.0
  YOLO Format: (421.5, 309.5, 553.0, 223.0)

✓ Faces stored: 3

Stored Face IDs:
  - face_1
    File: face_1.jpg (12,345 bytes)
  - face_2
    File: face_2.jpg (13,456 bytes)
  - face_3
    File: face_3.jpg (11,234 bytes)

✓ Successfully stored 3 faces to filesystem
✓ Storage location: /tmp/test_faces_xyz123

📝 Database Storage:
  Session ID: -10000
  Face IDs: ['face_1', 'face_2', 'face_3']
  Note: Database entries attempted (check _store_face_in_db logs)

================================================================================
TEST 7: Store Face in Database
================================================================================
Attempting to store in database:
  Session ID: -10000
  Face ID: face_test_001

✓ _store_face_in_db executed without exceptions
✓ Check application logs for database insertion status

📝 Expected SQL:
  INSERT INTO people_info (session_id, face_id)
  VALUES ('-10000', 'face_test_001')
  ON CONFLICT DO NOTHING

================================================================================
TEST SUMMARY
================================================================================
Tests run: 7
Successes: 7
Failures: 0
Errors: 0
Skipped: 0
================================================================================
```

## Test Parameters

| Parameter | Value | Description |
|-----------|-------|-------------|
| Test Image | `image.png` | Must contain exactly 3 faces |
| Session ID | `-10000` | Used for database testing |
| Expected Faces | `3` | Test will fail if not exactly 3 |
| Storage Format | `face_{N}.jpg` | Sequential numbering |
| YOLO Bbox | Auto-calculated | Encompasses all detected faces |

## Database Testing

The test suite attempts to store face metadata in the database:

```sql
INSERT INTO people_info (session_id, face_id)
VALUES ('-10000', 'face_1')
ON CONFLICT DO NOTHING;

INSERT INTO people_info (session_id, face_id)
VALUES ('-10000', 'face_2')
ON CONFLICT DO NOTHING;

INSERT INTO people_info (session_id, face_id)
VALUES ('-10000', 'face_3')
ON CONFLICT DO NOTHING;
```

**Note**: Database operations may fail in test environment. Tests handle this gracefully.

## Troubleshooting

### Error: "DeepFace not available"
```bash
pip install deepface retinaface
```

### Error: "Test image not found"
- Add `image.png` to `test/testdata/cv_services/face/`
- Must be a valid image file (PNG/JPEG)

### Error: "Expected 3 faces, but detected X"
- Your test image doesn't have exactly 3 detectable faces
- Replace with a clearer image
- Ensure faces are front-facing and well-lit

### Error: "No module named 'cv2'"
```bash
pip install opencv-python
```

### Warning: "Database operation failed"
- Expected in test environment without running backend
- Tests will still pass
- Database integration tested separately with backend running

## Adding More Tests

To add more test cases:

1. Add method to `TestDeepFaceService` class
2. Name it `test_XX_description` (where XX is sequential number)
3. Use existing setup/teardown fixtures
4. Follow existing test patterns

Example:
```python
def test_08_custom_test(self):
    """Test 8: Description"""
    print(f"\n{'='*80}")
    print("TEST 8: Custom Test")
    print(f"{'='*80}")
    
    # Your test code here
    
    print("✓ Test completed")
```

## Integration with CI/CD

Add to your CI/CD pipeline:

```yaml
# .github/workflows/test.yml
- name: Run Face Recognition Tests
  run: |
    pip install deepface retinaface opencv-python Pillow
    python test/cv_services/face/test_face_implementation.py
```

## Notes

- Tests use temporary directories for file operations
- All test files are cleaned up automatically
- Database operations are logged but don't fail tests
- Tests are designed to run independently
- Session ID "-10000" is used to avoid conflicts with real data
