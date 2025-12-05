"""Test script for face detection and tracking implementations."""

import os
import sys
from pathlib import Path

# Add parent directories to path to enable imports
project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root))

from services.cv_services.face.implementation import DeepFaceService, FaceTracker


def test_deepface_service():
    """Test basic face detection and embedding extraction."""
    print("=" * 60)
    print("Testing DeepFaceService")
    print("=" * 60)
    
    service = DeepFaceService(model_name="Facenet", detector_backend="retinaface")
    
    # You'll need to provide a test image path
    test_image = "path/to/test/image.jpg"
    
    if not os.path.exists(test_image):
        print(f"❌ Test image not found: {test_image}")
        print("Please provide a valid image path to test.")
        return
    
    print(f"\n📸 Testing with image: {test_image}")
    
    # Test 1: Extract all faces
    print("\n1️⃣ Testing extract_all_faces_embeddings...")
    results = service.extract_all_faces_embeddings(test_image)
    print(f"   ✅ Detected {len(results)} face(s)")
    
    for i, face in enumerate(results):
        print(f"   Face {i+1}:")
        print(f"      - Confidence: {face['confidence']:.4f}")
        print(f"      - BBox: x={face['bbox']['x']}, y={face['bbox']['y']}, "
              f"w={face['bbox']['w']}, h={face['bbox']['h']}")
        print(f"      - Embedding shape: {len(face['embedding'])} dimensions")
    
    # Test 2: Extract faces in region
    if results:
        print("\n2️⃣ Testing extract_faces_embeddings_in_region...")
        # Define a region (you can adjust these coordinates)
        region = (0, 0, 500, 500)  # (x1, y1, x2, y2)
        region_results = service.extract_faces_embeddings_in_region(test_image, region)
        print(f"   ✅ Detected {len(region_results)} face(s) in region {region}")
    
    # Test 3: Find most similar face
    if len(results) >= 2:
        print("\n3️⃣ Testing find_most_similar_face...")
        query_embedding = results[0]["embedding"]
        embeddings_dict = {
            f"face_{i}": face["embedding"] 
            for i, face in enumerate(results[1:])
        }
        
        match = service.find_most_similar_face(query_embedding, embeddings_dict, threshold=0.5)
        if match:
            print(f"   ✅ Found match: {match}")
        else:
            print("   ℹ️ No match found above threshold")
    
    print("\n✅ DeepFaceService tests completed!\n")


def test_face_tracker():
    """Test face tracking across frames."""
    print("=" * 60)
    print("Testing FaceTracker")
    print("=" * 60)
    
    tracker = FaceTracker(model_name="Facenet", detector_backend="retinaface")
    
    # You'll need to provide test frame paths
    frame_paths = [
        "path/to/frame1.jpg",
        "path/to/frame2.jpg",
        "path/to/frame3.jpg"
    ]
    
    # Define region to track (you can adjust)
    region = (0, 0, 1000, 1000)  # (x1, y1, x2, y2)
    
    print(f"\n📹 Testing face tracking across {len(frame_paths)} frames")
    print(f"   Region: {region}")
    
    for i, frame_path in enumerate(frame_paths):
        if not os.path.exists(frame_path):
            print(f"\n❌ Frame {i+1} not found: {frame_path}")
            print("Please provide valid frame paths to test tracking.")
            return
        
        print(f"\n⏱️ Processing frame {i+1}...")
        tracker.update_faces(frame_path, region)
        
        tracked = tracker.get_tracked_faces()
        print(f"   ✅ Currently tracking {len(tracked)} face(s)")
        
        for face_id, face_data in tracked.items():
            print(f"      - ID: {face_id[:8]}...")
            print(f"        Confidence: {face_data['confidence']:.4f}")
            print(f"        BBox: x={face_data['bbox']['x']}, y={face_data['bbox']['y']}, "
                  f"w={face_data['bbox']['w']}, h={face_data['bbox']['h']}")
    
    print("\n✅ FaceTracker tests completed!\n")


def main():
    """Run all tests."""
    print("\n🚀 Starting Face Service Tests\n")
    
    try:
        test_deepface_service()
    except Exception as e:
        print(f"❌ DeepFaceService test failed: {e}")
    
    print("\n" + "-" * 60 + "\n")
    
    try:
        test_face_tracker()
    except Exception as e:
        print(f"❌ FaceTracker test failed: {e}")
    
    print("\n🏁 All tests completed!\n")


if __name__ == "__main__":
    main()
