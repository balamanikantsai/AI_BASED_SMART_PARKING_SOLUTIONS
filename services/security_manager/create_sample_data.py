"""
Create Sample Data for Intrusion Detection System
This script:
1. Converts face images to embeddings using DeepFace
2. Extracts parking slot coordinates from reference image
3. Populates SQLite database with sample data
"""

import cv2
import numpy as np
import sqlite3
import json
import os
from deepface import DeepFace
import pickle

# ================================
# CONFIGURATION
# ================================
DATABASE_PATH = "parking_system.db"
PARKING_LOT_IMAGE = "../parking_lot_reference.jpeg"
SAMPLE_FACES_FOLDER = "../sample_faces"

# Owner data
OWNERS = [
    {
        "name": "owner1",
        "car": "Blue Honda",
        "plate": "ABC-1234",
        "slot": "P1",
        "face_image": "owner1.png"  # Has face image
    },
    {
        "name": "owner2",
        "car": "Red Tesla",
        "plate": "XYZ-5678",
        "slot": "P2",
        "face_image": "owner2.png"  # Has face image
    },
    {
        "name": "owner3",
        "car": "White Toyota",
        "plate": "LMN-9012",
        "slot": "P3",
        "face_image": "owner3.png"  # Has face image
    }
]

# ================================
# STEP 1: EXTRACT PARKING COORDINATES
# ================================
def extract_parking_coordinates(image_path):
    """
    Interactive tool to manually select parking slot coordinates.
    Click to mark the 4 corners of each parking slot.
    """
    print("\n" + "="*80)
    print("STEP 1: EXTRACT PARKING SLOT COORDINATES")
    print("="*80)
    
    if not os.path.exists(image_path):
        print(f"[ERROR] Parking lot image not found: {image_path}")
        return None
    
    # Load image
    img = cv2.imread(image_path)
    if img is None:
        print(f"[ERROR] Failed to load image: {image_path}")
        return None
    
    print(f"[INFO] Loaded parking lot image: {img.shape[1]}x{img.shape[0]}")
    
    # Load coordinates from JSON file created by select_parking_coordinates.py
    coords_file = "parking_slot_coordinates.json"
    if not os.path.exists(coords_file):
        print(f"[ERROR] Coordinates file not found: {coords_file}")
        print(f"   Please run: python select_parking_coordinates.py")
        return None
    
    with open(coords_file, 'r') as f:
        coords_data = json.load(f)
    
    # Convert to database format
    slots = {}
    for slot_id, coords in coords_data.items():
        slots[slot_id] = {
            "slot_id": slot_id,
            "coordinates": [
                {"x": p[0], "y": p[1]} for p in coords['points']
            ]
        }
    
    print(f"[INFO] Loaded parking slot coordinates from {coords_file}:")
    for slot_id in slots:
        print(f"  - {slot_id}: 4 points (quadrilateral)")
    
    print("\n[INFO] Using predefined parking slot coordinates:")
    for slot_id, data in slots.items():
        coords = data["coordinates"]
        print(f"  - {slot_id}: Top-left ({coords[0]['x']}, {coords[0]['y']}), "
              f"Bottom-right ({coords[2]['x']}, {coords[2]['y']})")
    
    return slots

# ================================
# STEP 2: CONVERT FACES TO EMBEDDINGS
# ================================
def convert_face_to_embedding(image_path, owner_name):
    """
    Convert a face image to embedding using DeepFace.
    """
    print(f"\n[PROCESSING] Converting face to embedding: {owner_name}")
    print(f"  - Image: {image_path}")
    
    try:
        # Extract embedding using DeepFace
        result = DeepFace.represent(
            img_path=image_path,
            model_name="Facenet",
            detector_backend="retinaface",
            enforce_detection=True
        )
        
        # Extract embedding vector
        embedding = result[0]["embedding"]
        confidence = result[0].get("face_confidence", 0.99)
        
        print(f"  ✅ Success!")
        print(f"  - Embedding dimensions: {len(embedding)}")
        print(f"  - Confidence: {confidence:.4f}")
        
        return {
            "embedding": embedding,
            "confidence": confidence,
            "model": "Facenet",
            "detector": "retinaface"
        }
        
    except Exception as e:
        print(f"  ❌ Failed: {e}")
        return None

# ================================
# STEP 3: POPULATE DATABASE
# ================================
def populate_database(slots_data, owners_data):
    """
    Populate SQLite database with sample data.
    """
    print("\n" + "="*80)
    print("STEP 3: POPULATE DATABASE")
    print("="*80)
    
    if not os.path.exists(DATABASE_PATH):
        print(f"[ERROR] Database not found: {DATABASE_PATH}")
        print("Please run create_database.py first!")
        return False
    
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()
    
    try:
        # Clear existing data
        print("\n[CLEANUP] Clearing existing sample data...")
        cursor.execute("DELETE FROM people_info")
        cursor.execute("DELETE FROM sessions")
        cursor.execute("DELETE FROM parking_slot")
        # Reset autoincrement counter for sessions table
        cursor.execute("DELETE FROM sqlite_sequence WHERE name='sessions'")
        conn.commit()
        print("  ✅ Existing data cleared and session counter reset")
        
        # Insert parking slots
        print("\n[INSERT] Adding parking slots...")
        for slot_id, slot_data in slots_data.items():
            coordinates_json = json.dumps(slot_data["coordinates"])
            cursor.execute("""
                INSERT INTO parking_slot (slot_id, status, location)
                VALUES (?, ?, ?)
            """, (slot_id, "occupied", coordinates_json))
            print(f"  ✅ {slot_id} added with coordinates")
        
        conn.commit()
        
        # Insert sessions and people info
        print("\n[INSERT] Adding sessions and face embeddings...")
        for owner in owners_data:
            # Insert session
            cursor.execute("""
                INSERT INTO sessions (vehicle_plate_number, slot_id, status, start_timestamp)
                VALUES (?, ?, ?, datetime('now'))
            """, (owner["plate"], owner["slot"], "parked"))
            
            session_id = cursor.lastrowid
            print(f"\n  ✅ Session created: {owner['name']}")
            print(f"     - Car: {owner['car']} ({owner['plate']})")
            print(f"     - Slot: {owner['slot']}")
            print(f"     - Session ID: {session_id}")
            
            # Insert face embedding if available
            if owner["embedding_data"]:
                embedding_blob = pickle.dumps(owner["embedding_data"]["embedding"])
                
                cursor.execute("""
                    INSERT INTO people_info (session_id, face_id, confidence, embedding)
                    VALUES (?, ?, ?, ?)
                """, (
                    session_id,
                    f"{owner['name']}_face",
                    owner["embedding_data"]["confidence"],
                    embedding_blob
                ))
                
                print(f"     - Face embedding stored (128 dimensions)")
                print(f"     - Confidence: {owner['embedding_data']['confidence']:.4f}")
            else:
                print(f"     - No face image provided for {owner['name']}")
        
        conn.commit()
        
        # Verify data
        print("\n" + "="*80)
        print("DATABASE VERIFICATION")
        print("="*80)
        
        cursor.execute("SELECT COUNT(*) FROM parking_slot")
        slot_count = cursor.fetchone()[0]
        print(f"\n✅ Parking slots: {slot_count}")
        
        cursor.execute("SELECT COUNT(*) FROM sessions")
        session_count = cursor.fetchone()[0]
        print(f"✅ Sessions: {session_count}")
        
        cursor.execute("SELECT COUNT(*) FROM people_info")
        people_count = cursor.fetchone()[0]
        print(f"✅ Face embeddings: {people_count}")
        
        # Show sample data
        print("\n" + "="*80)
        print("SAMPLE DATA SUMMARY")
        print("="*80)
        
        cursor.execute("""
            SELECT s.session_id, s.vehicle_plate_number, s.slot_id, 
                   CASE WHEN p.face_id IS NOT NULL THEN 'Yes' ELSE 'No' END as has_face
            FROM sessions s
            LEFT JOIN people_info p ON s.session_id = p.session_id
        """)
        
        print("\n| Session | Plate      | Slot | Face Embedding |")
        print("|---------|------------|------|----------------|")
        for row in cursor.fetchall():
            print(f"| {row[0]:7} | {row[1]:10} | {row[2]:4} | {row[3]:14} |")
        
        print("\n" + "="*80)
        print("✅ DATABASE POPULATED SUCCESSFULLY!")
        print("="*80)
        
        return True
        
    except Exception as e:
        print(f"\n❌ [ERROR] Database operation failed: {e}")
        conn.rollback()
        return False
        
    finally:
        conn.close()

# ================================
# MAIN EXECUTION
# ================================
if __name__ == "__main__":
    print("\n" + "="*80)
    print("CREATE SAMPLE DATA FOR INTRUSION DETECTION SYSTEM")
    print("="*80)
    
    # Step 1: Extract parking coordinates
    slots_data = extract_parking_coordinates(PARKING_LOT_IMAGE)
    if not slots_data:
        print("\n❌ Failed to extract parking coordinates!")
        exit(1)
    
    # Step 2: Process face images and convert to embeddings
    print("\n" + "="*80)
    print("STEP 2: CONVERT FACE IMAGES TO EMBEDDINGS")
    print("="*80)
    
    for owner in OWNERS:
        if owner["face_image"]:
            face_path = os.path.join(SAMPLE_FACES_FOLDER, owner["face_image"])
            if os.path.exists(face_path):
                embedding_data = convert_face_to_embedding(face_path, owner["name"])
                owner["embedding_data"] = embedding_data
            else:
                print(f"\n⚠️  [WARNING] Face image not found: {face_path}")
                owner["embedding_data"] = None
        else:
            owner["embedding_data"] = None
    
    # Step 3: Populate database
    success = populate_database(slots_data, OWNERS)
    
    if success:
        print("\n✅ All sample data created successfully!")
        print("\nNext steps:")
        print("1. Run test_step2_thread_creation.py to test multi-camera processing")
        print("2. Implement whitelist matching in threads")
        print("3. Test with actual videos")
    else:
        print("\n❌ Failed to create sample data!")
