"""
Test Image Generator for Face Recognition Tests

This script helps generate or download a test image with 3 faces.
Place the generated/downloaded image as 'image.png' in the test data directory.
"""

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import sys

# Add project root to path
project_root = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(project_root))


def generate_placeholder_image():
    """Generate a placeholder image with 3 face regions marked"""
    
    # Create image (800x600 pixels)
    width, height = 800, 600
    img = Image.new('RGB', (width, height), color='lightblue')
    draw = ImageDraw.Draw(img)
    
    # Define 3 face positions (x, y, size)
    faces = [
        (150, 200, 120),  # Face 1: Left
        (400, 180, 130),  # Face 2: Center
        (600, 220, 110),  # Face 3: Right
    ]
    
    # Draw face placeholders
    for idx, (x, y, size) in enumerate(faces, 1):
        # Draw oval for face
        draw.ellipse(
            [x - size//2, y - size//2, x + size//2, y + size//2],
            fill='peachpuff',
            outline='black',
            width=3
        )
        
        # Draw eyes
        eye_y = y - size//4
        eye_size = size // 8
        draw.ellipse(
            [x - size//4 - eye_size, eye_y - eye_size, 
             x - size//4 + eye_size, eye_y + eye_size],
            fill='black'
        )
        draw.ellipse(
            [x + size//4 - eye_size, eye_y - eye_size, 
             x + size//4 + eye_size, eye_y + eye_size],
            fill='black'
        )
        
        # Draw smile
        smile_y = y + size//4
        draw.arc(
            [x - size//3, smile_y - size//6, x + size//3, smile_y + size//6],
            start=0,
            end=180,
            fill='black',
            width=3
        )
        
        # Draw label
        try:
            font = ImageFont.truetype("arial.ttf", 20)
        except:
            font = ImageFont.load_default()
        
        text = f"Face {idx}"
        bbox = draw.textbbox((0, 0), text, font=font)
        text_width = bbox[2] - bbox[0]
        draw.text(
            (x - text_width//2, y + size//2 + 20),
            text,
            fill='black',
            font=font
        )
    
    # Add title
    try:
        title_font = ImageFont.truetype("arial.ttf", 30)
    except:
        title_font = ImageFont.load_default()
    
    title = "Test Image: 3 Faces"
    bbox = draw.textbbox((0, 0), title, font=title_font)
    title_width = bbox[2] - bbox[0]
    draw.text(
        ((width - title_width)//2, 30),
        title,
        fill='darkblue',
        font=title_font
    )
    
    return img


def main():
    """Generate test image"""
    # Get test data directory
    test_data_dir = project_root / "test" / "testdata" / "cv_services" / "face"
    test_data_dir.mkdir(parents=True, exist_ok=True)
    
    output_path = test_data_dir / "image.png"
    
    print("="*80)
    print("Test Image Generator for Face Recognition")
    print("="*80)
    print(f"\nOutput directory: {test_data_dir}")
    print(f"Output file: {output_path}")
    
    if output_path.exists():
        response = input(f"\n⚠️  File already exists. Overwrite? (y/n): ")
        if response.lower() != 'y':
            print("Cancelled.")
            return
    
    print("\nGenerating placeholder image with 3 faces...")
    img = generate_placeholder_image()
    
    # Save image
    img.save(output_path, format='PNG')
    
    print(f"✓ Image saved: {output_path}")
    print(f"✓ Image size: {img.size[0]}x{img.size[1]} pixels")
    print(f"✓ File size: {output_path.stat().st_size:,} bytes")
    
    print("\n" + "="*80)
    print("IMPORTANT NOTES:")
    print("="*80)
    print("This is a PLACEHOLDER image with simple face drawings.")
    print("For accurate testing with DeepFace/RetinaFace, you should:")
    print("  1. Replace this with a REAL photo containing 3 people")
    print("  2. Use a stock photo from websites like Unsplash or Pexels")
    print("  3. Ensure faces are clearly visible and front-facing")
    print("\nRecommended search terms: 'three people portrait', 'group photo 3 people'")
    print("="*80)


if __name__ == "__main__":
    main()
