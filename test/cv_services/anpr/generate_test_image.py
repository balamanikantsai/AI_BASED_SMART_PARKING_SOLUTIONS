"""
Generate a synthetic test image for ANPR testing.

This script creates a simple image with a license plate overlay
if no test image is available.

Usage:
    python test/cv_services/anpr/generate_test_image.py
"""

import sys
from pathlib import Path

# Add project root to path
REPO_ROOT = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(REPO_ROOT))


def generate_test_image():
    """Generate a synthetic test image with license plate"""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        print("ERROR: Pillow (PIL) is required to generate test images")
        print("Install with: pip install pillow")
        return False
    
    # Output path
    output_path = REPO_ROOT / "test" / "testdata" / "cv_services" / "anpr" / "car.png"
    
    # Image dimensions
    width, height = 800, 600
    
    # Create base image (gray background)
    img = Image.new('RGB', (width, height), color=(200, 200, 200))
    draw = ImageDraw.Draw(img)
    
    # Draw a simple "car" (rectangle)
    car_x1, car_y1 = 150, 200
    car_x2, car_y2 = 650, 500
    draw.rectangle([car_x1, car_y1, car_x2, car_y2], fill=(50, 50, 150), outline=(0, 0, 0), width=3)
    
    # Draw windows
    window_y = 250
    draw.rectangle([200, window_y, 350, window_y+80], fill=(100, 150, 200), outline=(0, 0, 0), width=2)
    draw.rectangle([450, window_y, 600, window_y+80], fill=(100, 150, 200), outline=(0, 0, 0), width=2)
    
    # Draw license plate background (white rectangle)
    plate_x1, plate_y1 = 300, 450
    plate_x2, plate_y2 = 500, 490
    draw.rectangle([plate_x1, plate_y1, plate_x2, plate_y2], fill=(255, 255, 255), outline=(0, 0, 0), width=2)
    
    # Try to load a font, fallback to default if not available
    try:
        font = ImageFont.truetype("arial.ttf", 28)
    except:
        try:
            font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 28)
        except:
            font = ImageFont.load_default()
    
    # Draw plate number
    plate_text = "UP32NN7654"
    
    # Calculate text position (centered on plate)
    try:
        bbox = draw.textbbox((0, 0), plate_text, font=font)
        text_width = bbox[2] - bbox[0]
        text_height = bbox[3] - bbox[1]
    except:
        # Fallback for older Pillow versions
        text_width, text_height = 150, 20
    
    text_x = plate_x1 + (plate_x2 - plate_x1 - text_width) // 2
    text_y = plate_y1 + (plate_y2 - plate_y1 - text_height) // 2
    
    draw.text((text_x, text_y), plate_text, fill=(0, 0, 0), font=font)
    
    # Draw wheels
    wheel_radius = 40
    draw.ellipse([220-wheel_radius, 480, 220+wheel_radius, 560], fill=(30, 30, 30), outline=(0, 0, 0), width=2)
    draw.ellipse([580-wheel_radius, 480, 580+wheel_radius, 560], fill=(30, 30, 30), outline=(0, 0, 0), width=2)
    
    # Add some details
    draw.rectangle([car_x1+50, car_y1+20, car_x1+80, car_y1+40], fill=(255, 200, 0), outline=(0, 0, 0))  # Headlight
    draw.rectangle([car_x2-80, car_y1+20, car_x2-50, car_y1+40], fill=(255, 200, 0), outline=(0, 0, 0))  # Headlight
    
    # Save image
    output_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(output_path)
    
    print(f"✓ Test image generated: {output_path}")
    print(f"  Plate number: {plate_text}")
    print(f"  Dimensions: {width}x{height}")
    print(f"  File size: {output_path.stat().st_size} bytes")
    
    return True


def main():
    """Main function"""
    print("=" * 70)
    print("ANPR Test Image Generator")
    print("=" * 70)
    print()
    
    test_image_path = REPO_ROOT / "test" / "testdata" / "cv_services" / "anpr" / "car.png"
    
    if test_image_path.exists():
        print(f"⚠ Test image already exists: {test_image_path}")
        response = input("Overwrite? (y/N): ").strip().lower()
        if response != 'y':
            print("Cancelled.")
            return 0
    
    success = generate_test_image()
    
    if success:
        print()
        print("=" * 70)
        print("✓ Success! You can now run ANPR tests:")
        print("  python test/cv_services/anpr/test_anpr_implementation.py")
        print("=" * 70)
        return 0
    else:
        return 1


if __name__ == "__main__":
    sys.exit(main())
