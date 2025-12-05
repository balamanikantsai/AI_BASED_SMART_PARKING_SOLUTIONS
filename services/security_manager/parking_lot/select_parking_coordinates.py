"""
Interactive tool to manually select parking slot coordinates from an image.
Click on the image to mark 4 corners of each parking slot (trapezium/quadrilateral).

Usage:
    python select_parking_coordinates.py

Instructions:
    1. The parking lot image will be displayed
    2. For each parking slot (P1, P2, P3):
       - Click on all 4 CORNERS in order (clockwise or counter-clockwise)
    3. Press 'c' to confirm and move to next slot
    4. Press 'r' to reset current slot
    5. Press 'q' to quit without saving
    6. After all slots are marked, coordinates will be saved to parking_slot_coordinates.json
"""

import cv2
import json
import os
import numpy as np

# Configuration
PARKING_LOT_IMAGE = "parking_lot_reference.jpeg"
OUTPUT_JSON = "parking_slot_coordinates.json"
SLOT_IDS = ["P1", "P2", "P3"]

# Global variables for mouse callback
current_slot_index = 0
points = []
temp_image = None
original_image = None
all_coordinates = {}

def mouse_callback(event, x, y, flags, param):
    """Handle mouse click events for coordinate selection"""
    global points, temp_image
    
    if event == cv2.EVENT_LBUTTONDOWN:
        if len(points) < 4:
            points.append((x, y))
            print(f"  📍 Point {len(points)}: ({x}, {y})")
            
            # Draw point on image
            cv2.circle(temp_image, (x, y), 5, (0, 255, 0), -1)
            cv2.putText(temp_image, str(len(points)), (x+10, y-10),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
            
            # Draw lines between points
            if len(points) > 1:
                cv2.line(temp_image, points[-2], points[-1], (0, 255, 0), 2)
            
            # If all 4 points selected, close the polygon
            if len(points) == 4:
                cv2.line(temp_image, points[-1], points[0], (0, 255, 0), 2)
                # Fill polygon with semi-transparent color
                overlay = temp_image.copy()
                pts = np.array(points, np.int32)
                cv2.fillPoly(overlay, [pts], (0, 255, 0))
                cv2.addWeighted(overlay, 0.3, temp_image, 0.7, 0, temp_image)
                
                # Add slot label at first point
                slot_name = SLOT_IDS[current_slot_index]
                cv2.putText(temp_image, slot_name, (points[0][0], points[0][1] - 10), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
                print(f"  ✅ Quadrilateral drawn for {slot_name}")
                print(f"     Press 'c' to confirm, 'r' to reset")
            
            cv2.imshow("Select Parking Coordinates", temp_image)

def reset_current_slot():
    """Reset the current slot selection"""
    global points, temp_image, original_image
    points = []
    temp_image = original_image.copy()
    
    # Redraw all confirmed slots
    for slot_id, coords in all_coordinates.items():
        pts = np.array(coords['points'], np.int32)
        cv2.polylines(temp_image, [pts], True, (255, 0, 0), 2)
        overlay = temp_image.copy()
        cv2.fillPoly(overlay, [pts], (255, 0, 0))
        cv2.addWeighted(overlay, 0.2, temp_image, 0.8, 0, temp_image)
        cv2.putText(temp_image, slot_id, 
                   tuple(coords['points'][0]),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 0, 0), 2)
    
    cv2.imshow("Select Parking Coordinates", temp_image)
    print("  🔄 Reset current slot")

def main():
    global current_slot_index, points, temp_image, original_image, all_coordinates
    
    print("=" * 70)
    print("PARKING SLOT COORDINATE SELECTOR")
    print("=" * 70)
    
    # Check if image exists
    if not os.path.exists(PARKING_LOT_IMAGE):
        print(f"❌ Error: Parking lot image not found: {PARKING_LOT_IMAGE}")
        print(f"   Please place the parking lot reference image in the current directory.")
        return
    
    # Load parking lot image
    original_image = cv2.imread(PARKING_LOT_IMAGE)
    if original_image is None:
        print(f"❌ Error: Could not load image: {PARKING_LOT_IMAGE}")
        return
    
    height, width = original_image.shape[:2]
    print(f"\n[INFO] Loaded parking lot image: {width}x{height}")
    print(f"[INFO] Selecting coordinates for {len(SLOT_IDS)} parking slots: {', '.join(SLOT_IDS)}")
    
    temp_image = original_image.copy()
    
    # Create window and set mouse callback
    cv2.namedWindow("Select Parking Coordinates")
    cv2.setMouseCallback("Select Parking Coordinates", mouse_callback)
    
    print("\n" + "=" * 70)
    print("INSTRUCTIONS:")
    print("=" * 70)
    print("1. Click on all 4 CORNERS of the parking slot (in order)")
    print("2. The polygon will be drawn automatically after 4 points")
    print("3. Press 'c' to CONFIRM and move to next slot")
    print("4. Press 'r' to RESET current slot (if you made a mistake)")
    print("5. Press 'q' to QUIT without saving")
    print("=" * 70)
    
    # Process each parking slot
    while current_slot_index < len(SLOT_IDS):
        slot_id = SLOT_IDS[current_slot_index]
        print(f"\n[SLOT {current_slot_index + 1}/{len(SLOT_IDS)}] Marking '{slot_id}'...")
        print("  👆 Click all 4 corners (clockwise or counter-clockwise)")
        
        cv2.imshow("Select Parking Coordinates", temp_image)
        
        while True:
            key = cv2.waitKey(1) & 0xFF
            
            # Confirm current slot
            if key == ord('c'):
                if len(points) == 4:
                    all_coordinates[slot_id] = {
                        "points": [list(p) for p in points]
                    }
                    print(f"  ✅ '{slot_id}' confirmed!")
                    for i, p in enumerate(points, 1):
                        print(f"     Point {i}: {p}")
                    
                    # Move to next slot
                    current_slot_index += 1
                    points = []
                    
                    # Draw confirmed slots in blue
                    temp_image = original_image.copy()
                    for confirmed_slot_id, coords in all_coordinates.items():
                        pts = np.array(coords['points'], np.int32)
                        cv2.polylines(temp_image, [pts], True, (255, 0, 0), 2)
                        overlay = temp_image.copy()
                        cv2.fillPoly(overlay, [pts], (255, 0, 0))
                        cv2.addWeighted(overlay, 0.2, temp_image, 0.8, 0, temp_image)
                        cv2.putText(temp_image, confirmed_slot_id, 
                                   tuple(coords['points'][0]),
                                   cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 0, 0), 2)
                    cv2.imshow("Select Parking Coordinates", temp_image)
                    break
                else:
                    print(f"  ⚠️  Please select all 4 corners first (you have {len(points)}/4 points)")
            
            # Reset current slot
            elif key == ord('r'):
                reset_current_slot()
            
            # Quit without saving
            elif key == ord('q'):
                print("\n❌ Cancelled by user. Exiting without saving.")
                cv2.destroyAllWindows()
                return
    
    # All slots marked, save to JSON
    print("\n" + "=" * 70)
    print("SAVING COORDINATES")
    print("=" * 70)
    
    # Save to JSON file
    with open(OUTPUT_JSON, 'w') as f:
        json.dump(all_coordinates, f, indent=2)
    
    print(f"✅ Coordinates saved to: {OUTPUT_JSON}")
    print("\nSummary:")
    for slot_id, coords in all_coordinates.items():
        print(f"  {slot_id}:")
        for i, p in enumerate(coords['points'], 1):
            print(f"    Point {i}: {p}")
    
    print("\n[INFO] Press any key to close the window...")
    cv2.waitKey(0)
    cv2.destroyAllWindows()
    
    print("\n✅ Done! You can now use these coordinates in your parking system.")

if __name__ == "__main__":
    main()
