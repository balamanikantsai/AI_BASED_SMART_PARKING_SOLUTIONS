# ANPR Test Data

This directory contains test images for ANPR (Automatic Number Plate Recognition) testing.

## Required Test Image

### car.png

**Specifications:**
- **Filename**: `car.png`
- **License Plate Number**: `UP32NN7654`
- **Format**: PNG or JPEG
- **Requirements**:
  - Image should contain a clear view of the vehicle with visible license plate
  - Plate number should be readable: **UP32NN7654**
  - Recommended resolution: 640x480 or higher
  - Image should be well-lit with minimal blur

**Path**: `test/testdata/cv_services/anpr/car.png`

## How to Add Test Image

1. Place your test image named `car.png` in this directory
2. Ensure the vehicle in the image has plate number: **UP32NN7654**
3. Run the tests:
   ```bash
   python test/cv_services/anpr/test_anpr_implementation.py
   ```

## Image Requirements

### Format
- PNG (preferred) or JPEG
- RGB color space
- Minimum 640x480 pixels

### Content
- Vehicle with visible license plate
- Plate number: **UP32NN7654**
- Good lighting conditions
- Minimal motion blur
- Front or rear view of vehicle

### Example Plate Formats (Indian)

Indian license plates follow this format:
```
[State Code][District Code][Series][Number]
```

For **UP32NN7654**:
- **UP** = Uttar Pradesh (State Code)
- **32** = District Code
- **NN** = Series Letters (1-2 letters)
- **7654** = Registration Number (3-4 digits)

## Alternative: Generate Test Image

If you don't have a real image, you can:

1. **Use a mock image with embedded text** (for SimpleRegexANPR testing):
   ```python
   # The test will work with text embedded in bytes
   test_bytes = b"Vehicle plate is UP32NN7654"
   ```

2. **Download a sample image**:
   - Search for "Indian car license plate UP32NN7654"
   - Or use any vehicle image and modify the expected plate in tests

3. **Generate synthetic plate image** (advanced):
   ```python
   from PIL import Image, ImageDraw, ImageFont
   
   # Create image with plate
   img = Image.new('RGB', (640, 480), color='white')
   draw = ImageDraw.Draw(img)
   # ... draw vehicle and plate ...
   img.save('test/testdata/cv_services/anpr/car.png')
   ```

## Test Behavior Without Image

If `car.png` is not present:
- Image loading tests will **FAIL**
- SimpleRegexANPR tests will **SKIP** real image tests
- FastALPRANPR tests will **SKIP** real image tests
- Other tests will continue normally

## Directory Structure

```
test/testdata/cv_services/anpr/
├── README.md           # This file
├── car.png             # TEST IMAGE (Required) - Place your test image here
└── .gitkeep           # (optional) Keep directory in git
```

## Notes

- The test suite is designed to be resilient - it will skip tests if the image is missing
- For CI/CD pipelines, ensure the test image is available or tests are configured to skip
- The image file should be committed to the repository for consistent testing
- File size should be reasonable (< 5MB recommended)

## License & Attribution

If using a test image from external sources:
- Ensure you have rights to use the image
- Provide attribution if required
- Consider using Creative Commons licensed images
- Or generate synthetic test images

## Troubleshooting

### "Test image not found"
- Ensure `car.png` exists in this directory
- Check file permissions (readable)
- Verify file path is correct

### "Image doesn't appear to be PNG or JPEG"
- Check file format with: `file car.png`
- Re-save image in PNG format
- Ensure file is not corrupted

### "No plate detected"
- Ensure plate is clearly visible
- Check image quality and lighting
- Verify plate number is exactly: **UP32NN7654**
- Try different image with better plate visibility
