"""
Script to generate test images with license plate numbers.
The image filename will be the plate number.

Usage:
    python generate_test_images.py UP32NN7654
    python generate_test_images.py KA01AB1234 MH12CD5678
"""

import sys
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFont
    HAS_PIL = True
except ImportError:
    HAS_PIL = False
    print("PIL (Pillow) not installed. Install with: pip install Pillow")


def create_plate_image(plate_number: str, output_path: Path, width: int = 600, height: int = 400):
    """Create a simple test image with a license plate"""
    if not HAS_PIL:
        print(f"Cannot create {output_path}: PIL not available")
        return False
    
    # Create image with white background
    img = Image.new('RGB', (width, height), color='white')
    draw = ImageDraw.Draw(img)
    
    # Draw a car silhouette (simple rectangle)
    car_color = (50, 50, 150)  # Dark blue
    draw.rectangle([100, 100, 500, 300], fill=car_color, outline='black', width=3)
    
    # Draw plate area (yellow/white rectangle at bottom)
    plate_bg_color = (255, 220, 50)  # Yellow
    plate_x1, plate_y1 = 200, 250
    plate_x2, plate_y2 = 400, 290
    draw.rectangle([plate_x1, plate_y1, plate_x2, plate_y2], 
                   fill=plate_bg_color, outline='black', width=2)
    
    # Draw plate number
    try:
        # Try to use a larger font
        font = ImageFont.truetype("arial.ttf", 24)
    except:
        # Fallback to default font
        font = ImageFont.load_default()
    
    # Center the text on the plate
    text = plate_number
    bbox = draw.textbbox((0, 0), text, font=font)
    text_width = bbox[2] - bbox[0]
    text_height = bbox[3] - bbox[1]
    
    text_x = plate_x1 + (plate_x2 - plate_x1 - text_width) // 2
    text_y = plate_y1 + (plate_y2 - plate_y1 - text_height) // 2
    
    draw.text((text_x, text_y), text, fill='black', font=font)
    
    # Save image
    img.save(output_path)
    print(f"✓ Created: {output_path}")
    return True


def main():
    if len(sys.argv) < 2:
        print("Usage: python generate_test_images.py PLATE_NUMBER [PLATE_NUMBER2 ...]")
        print("\nExample:")
        print("  python generate_test_images.py UP32NN7654")
        print("  python generate_test_images.py KA01AB1234 MH12CD5678")
        return 1
    
    script_dir = Path(__file__).parent
    
    for plate_number in sys.argv[1:]:
        # Clean plate number
        plate_clean = plate_number.upper().replace(' ', '')
        output_path = script_dir / f"{plate_clean}.png"
        
        if output_path.exists():
            print(f"⚠ Skipping {plate_clean}: File already exists")
            continue
        
        create_plate_image(plate_clean, output_path)
    
    print(f"\n✓ Done! Generated {len(sys.argv) - 1} test image(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
