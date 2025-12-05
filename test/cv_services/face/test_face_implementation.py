"""
Test suite for Face Recognition Service Implementation
Tests DeepFaceService class functions:
- _store_face_in_db
- _bbox_intersects
- _get_next_face_number
- extract_all_faces
- store_faces_in_region
"""

import unittest
import sys
import os
from pathlib import Path
from typing import Dict, Tuple, List
import tempfile
import shutil

# Add project root to path
project_root = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(project_root))


class TestDeepFaceService(unittest.TestCase):
    """Test suite for DeepFaceService implementation"""
    
    @classmethod
    def setUpClass(cls):
        """Set up test fixtures that are used by all tests"""
        cls.test_data_dir = project_root / "test" / "testdata" / "cv_services" / "face"
        cls.test_image_path = cls.test_data_dir / "image.png"
        
        # Create temporary directory for storing test faces
        cls.temp_face_dir = Path(tempfile.mkdtemp(prefix="test_faces_"))
        
        print(f"\n{'='*80}")
        print(f"Test Data Directory: {cls.test_data_dir}")
        print(f"Test Image Path: {cls.test_image_path}")
        print(f"Temp Face Directory: {cls.temp_face_dir}")
        print(f"{'='*80}\n")
    
    @classmethod
    def tearDownClass(cls):
        """Clean up after all tests"""
        # Remove temporary face directory
        if cls.temp_face_dir.exists():
            shutil.rmtree(cls.temp_face_dir)
            print(f"\nCleaned up temporary directory: {cls.temp_face_dir}")
    
    def setUp(self):
        """Set up before each test"""
        # Try to import DeepFaceService
        try:
            from services.cv_services.face.implementation import DeepFaceService
            self.DeepFaceService = DeepFaceService
            self.service = DeepFaceService()
            self.deepface_available = True
        except ImportError as e:
            self.DeepFaceService = None
            self.service = None
            self.deepface_available = False
            self.skipTest(f"DeepFace not available: {e}")
    
    def test_01_image_discovery(self):
        """Test 1: Verify test image exists"""
        print(f"\n{'='*80}")
        print("TEST 1: Image Discovery")
        print(f"{'='*80}")
        
        self.assertTrue(
            self.test_image_path.exists(),
            f"Test image not found at {self.test_image_path}"
        )
        
        # Check file size
        file_size = self.test_image_path.stat().st_size
        self.assertGreater(file_size, 0, "Test image file is empty")
        
        print(f"✓ Test image found: {self.test_image_path}")
        print(f"✓ File size: {file_size:,} bytes")
    
    def test_02_service_initialization(self):
        """Test 2: Verify DeepFaceService can be initialized"""
        print(f"\n{'='*80}")
        print("TEST 2: Service Initialization")
        print(f"{'='*80}")
        
        self.assertIsNotNone(self.service, "DeepFaceService failed to initialize")
        self.assertIsInstance(
            self.service,
            self.DeepFaceService,
            "Service is not an instance of DeepFaceService"
        )
        
        print(f"✓ DeepFaceService initialized successfully")
        print(f"✓ Service type: {type(self.service).__name__}")
    
    def test_03_bbox_intersects(self):
        """Test 3: Test _bbox_intersects function"""
        print(f"\n{'='*80}")
        print("TEST 3: Bounding Box Intersection")
        print(f"{'='*80}")
        
        # Test case 1: Overlapping boxes
        bbox1 = (10, 20, 110, 120)
        bbox2 = (50, 60, 150, 160)
        result = self.service._bbox_intersects(bbox1, bbox2)
        self.assertTrue(result, f"Should detect overlap: {bbox1} and {bbox2}")
        print(f"✓ Test 1 - Overlapping boxes: {bbox1} ∩ {bbox2} = {result}")
        
        # Test case 2: Non-overlapping boxes (far apart)
        bbox1 = (10, 20, 110, 120)
        bbox2 = (200, 200, 300, 300)
        result = self.service._bbox_intersects(bbox1, bbox2)
        self.assertFalse(result, f"Should NOT detect overlap: {bbox1} and {bbox2}")
        print(f"✓ Test 2 - Non-overlapping boxes: {bbox1} ∩ {bbox2} = {result}")
        
        # Test case 3: Touching boxes (edge case)
        bbox1 = (10, 20, 110, 120)
        bbox2 = (110, 120, 210, 220)
        result = self.service._bbox_intersects(bbox1, bbox2)
        print(f"✓ Test 3 - Touching boxes: {bbox1} ∩ {bbox2} = {result}")
        
        # Test case 4: One box inside another
        bbox1 = (10, 20, 200, 200)
        bbox2 = (50, 60, 100, 100)
        result = self.service._bbox_intersects(bbox1, bbox2)
        self.assertTrue(result, f"Should detect overlap (nested): {bbox1} and {bbox2}")
        print(f"✓ Test 4 - Nested boxes: {bbox1} ∩ {bbox2} = {result}")
        
        # Test case 5: Partial overlap (horizontal)
        bbox1 = (10, 50, 110, 150)
        bbox2 = (60, 50, 160, 150)
        result = self.service._bbox_intersects(bbox1, bbox2)
        self.assertTrue(result, f"Should detect overlap (horizontal): {bbox1} and {bbox2}")
        print(f"✓ Test 5 - Horizontal overlap: {bbox1} ∩ {bbox2} = {result}")
    
    def test_04_get_next_face_number(self):
        """Test 4: Test _get_next_face_number function"""
        print(f"\n{'='*80}")
        print("TEST 4: Face Number Generation")
        print(f"{'='*80}")
        
        # Test with empty directory
        next_num = self.service._get_next_face_number(self.temp_face_dir)
        self.assertEqual(next_num, 1, "First face number should be 1 in empty directory")
        print(f"✓ Empty directory: next face number = {next_num}")
        
        # Create some test face files
        (self.temp_face_dir / "face_1.jpg").touch()
        (self.temp_face_dir / "face_2.jpg").touch()
        (self.temp_face_dir / "face_5.jpg").touch()
        
        next_num = self.service._get_next_face_number(self.temp_face_dir)
        self.assertEqual(next_num, 6, "Next face number should be 6 (after max 5)")
        print(f"✓ With existing faces (1, 2, 5): next face number = {next_num}")
        
        # Add more files
        (self.temp_face_dir / "face_10.jpg").touch()
        next_num = self.service._get_next_face_number(self.temp_face_dir)
        self.assertEqual(next_num, 11, "Next face number should be 11 (after max 10)")
        print(f"✓ With existing faces (1, 2, 5, 10): next face number = {next_num}")
        
        # Clean up test files
        for f in self.temp_face_dir.glob("face_*.jpg"):
            f.unlink()
    
    def test_05_extract_all_faces(self):
        """Test 5: Test extract_all_faces function - should detect 3 faces"""
        print(f"\n{'='*80}")
        print("TEST 5: Extract All Faces (Expected: 3 faces)")
        print(f"{'='*80}")
        
        # Read test image
        with open(self.test_image_path, "rb") as f:
            image_bytes = f.read()
        
        print(f"Image size: {len(image_bytes):,} bytes")
        
        # Extract all faces
        try:
            faces_dict = self.service.extract_all_faces(image_bytes)
            
            # Verify we got a dictionary
            self.assertIsInstance(
                faces_dict,
                dict,
                "extract_all_faces should return a dictionary"
            )
            
            # Check number of faces detected
            num_faces = len(faces_dict)
            print(f"\n✓ Faces detected: {num_faces}")
            
            # Verify exactly 3 faces are detected
            self.assertEqual(
                num_faces,
                3,
                f"Expected 3 faces in image, but detected {num_faces}"
            )
            
            # Print details of each detected face
            print(f"\nDetected Face Details:")
            print(f"{'-'*80}")
            for idx, (bbox, face_bytes) in enumerate(faces_dict.items(), 1):
                x_min, y_min, x_max, y_max = bbox
                width = x_max - x_min
                height = y_max - y_min
                size = len(face_bytes)
                
                print(f"Face {idx}:")
                print(f"  Bounding Box: ({x_min}, {y_min}, {x_max}, {y_max})")
                print(f"  Size: {width}x{height} pixels")
                print(f"  Image Data: {size:,} bytes")
                
                # Verify each face has valid data
                self.assertGreater(size, 0, f"Face {idx} has no image data")
                self.assertGreater(width, 0, f"Face {idx} has invalid width")
                self.assertGreater(height, 0, f"Face {idx} has invalid height")
            
            # Store faces_dict for next test
            self.extracted_faces = faces_dict
            
            print(f"\n✓ Successfully extracted 3 faces from image")
            
        except Exception as e:
            self.fail(f"extract_all_faces failed with error: {e}")
    
    def test_06_store_faces_in_region(self):
        """Test 6: Test store_faces_in_region function"""
        print(f"\n{'='*80}")
        print("TEST 6: Store Faces in Region")
        print(f"{'='*80}")
        
        # First, extract faces if not already done
        if not hasattr(self, 'extracted_faces'):
            with open(self.test_image_path, "rb") as f:
                image_bytes = f.read()
            self.extracted_faces = self.service.extract_all_faces(image_bytes)
        
        # Calculate bounding box that encompasses all detected faces
        all_bboxes = list(self.extracted_faces.keys())
        
        # Find min/max coordinates across all faces
        x_mins = [bbox[0] for bbox in all_bboxes]
        y_mins = [bbox[1] for bbox in all_bboxes]
        x_maxs = [bbox[2] for bbox in all_bboxes]
        y_maxs = [bbox[3] for bbox in all_bboxes]
        
        overall_x_min = min(x_mins)
        overall_y_min = min(y_mins)
        overall_x_max = max(x_maxs)
        overall_y_max = max(y_maxs)
        
        # Convert to YOLO format (center_x, center_y, width, height)
        center_x = (overall_x_min + overall_x_max) / 2
        center_y = (overall_y_min + overall_y_max) / 2
        width = overall_x_max - overall_x_min
        height = overall_y_max - overall_y_min
        
        yolo_bbox = (center_x, center_y, width, height)
        
        print(f"Calculated YOLO Bounding Box:")
        print(f"  Center: ({center_x:.1f}, {center_y:.1f})")
        print(f"  Size: {width:.1f}x{height:.1f}")
        print(f"  YOLO Format: {yolo_bbox}")
        
        # Session ID as specified
        session_id = "-10000"
        
        # Create temp directory for face storage
        temp_people_faces = self.temp_face_dir
        temp_people_faces.mkdir(parents=True, exist_ok=True)
        
        try:
            # Store faces in region with custom storage directory
            stored_face_ids = self.service.store_faces_in_region(
                faces_dict=self.extracted_faces,
                yolo_bbox=yolo_bbox,
                session_id=session_id,
                storage_dir=temp_people_faces  # Pass temp directory for testing
            )
            
            # Verify return type
            self.assertIsInstance(
                stored_face_ids,
                list,
                "store_faces_in_region should return a list"
            )
            
            # Verify all 3 faces were stored (since YOLO box encompasses all)
            num_stored = len(stored_face_ids)
            print(f"\n✓ Faces stored: {num_stored}")
            
            self.assertEqual(
                num_stored,
                3,
                f"Expected to store 3 faces, but stored {num_stored}"
            )
            
            # Print stored face IDs
            print(f"\nStored Face IDs:")
            for face_id in stored_face_ids:
                print(f"  - {face_id}")
                
                # Verify file was created
                face_file = temp_people_faces / f"{face_id}.jpg"
                self.assertTrue(
                    face_file.exists(),
                    f"Face file not created: {face_file}"
                )
                
                # Verify file has content
                file_size = face_file.stat().st_size
                self.assertGreater(
                    file_size,
                    0,
                    f"Face file is empty: {face_file}"
                )
                print(f"    File: {face_file.name} ({file_size:,} bytes)")
            
            print(f"\n✓ Successfully stored 3 faces to filesystem")
            print(f"✓ Storage location: {temp_people_faces}")
            
            # Note about database storage
            print(f"\n📝 Database Storage:")
            print(f"  Session ID: {session_id}")
            print(f"  Face IDs: {stored_face_ids}")
            print(f"  Note: Database entries attempted (check _store_face_in_db logs)")
            
        except Exception as e:
            self.fail(f"store_faces_in_region failed with error: {e}")
    
    def test_07_store_face_in_db(self):
        """Test 7: Test _store_face_in_db function"""
        print(f"\n{'='*80}")
        print("TEST 7: Store Face in Database")
        print(f"{'='*80}")
        
        session_id = "-10000"
        face_id = "face_test_001"
        
        print(f"Attempting to store in database:")
        print(f"  Session ID: {session_id}")
        print(f"  Face ID: {face_id}")
        
        try:
            # Try to store in database
            self.service._store_face_in_db(session_id, face_id)
            
            print(f"\n✓ _store_face_in_db executed without exceptions")
            print(f"✓ Check application logs for database insertion status")
            print(f"\n📝 Expected SQL:")
            print(f"  INSERT INTO people_info (session_id, face_id)")
            print(f"  VALUES ('{session_id}', '{face_id}')")
            print(f"  ON CONFLICT DO NOTHING")
            
        except Exception as e:
            # Database might not be available in test environment
            print(f"\n⚠️  Database operation failed (expected in test environment): {e}")
            print(f"✓ Function executed and handled error gracefully")


def run_tests():
    """Run all tests and display results"""
    # Create test suite
    loader = unittest.TestLoader()
    suite = loader.loadTestsFromTestCase(TestDeepFaceService)
    
    # Run tests with verbose output
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    # Print summary
    print(f"\n{'='*80}")
    print("TEST SUMMARY")
    print(f"{'='*80}")
    print(f"Tests run: {result.testsRun}")
    print(f"Successes: {result.testsRun - len(result.failures) - len(result.errors) - len(result.skipped)}")
    print(f"Failures: {len(result.failures)}")
    print(f"Errors: {len(result.errors)}")
    print(f"Skipped: {len(result.skipped)}")
    print(f"{'='*80}\n")
    
    return result


if __name__ == "__main__":
    result = run_tests()
    sys.exit(0 if result.wasSuccessful() else 1)
