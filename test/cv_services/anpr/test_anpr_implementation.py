"""
Comprehensive test suite for ANPR (Automatic Number Plate Recognition) service.

Tests FastALPRANPR implementation with real image data.
Images in test/testdata/cv_services/anpr/ should be named as the plate number (e.g., UP32NN7654.png)
"""

import os
import sys
from pathlib import Path
from typing import List, Tuple

# Add project root to path
REPO_ROOT = Path(__file__).parent.parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

# Color codes for terminal output
GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
BLUE = "\033[94m"
CYAN = "\033[96m"
RESET = "\033[0m"


class ANPRTestSuite:
    """Test suite for ANPR implementations"""
    
    def __init__(self):
        self.passed = 0
        self.failed = 0
        self.skipped = 0
        self.test_images_dir = REPO_ROOT / "test" / "testdata" / "cv_services" / "anpr"
        self.test_images = self._discover_test_images()
        self.test_images = self._discover_test_images()
    
    def _discover_test_images(self) -> List[Tuple[Path, str]]:
        """Discover all test images in the testdata directory.
        
        Returns:
            List of tuples: (image_path, expected_plate_number)
            Plate number is extracted from filename (without extension)
        """
        images = []
        if not self.test_images_dir.exists():
            return images
        
        # Look for image files
        for ext in ['.png', '.jpg', '.jpeg', '.PNG', '.JPG', '.JPEG']:
            for img_path in self.test_images_dir.glob(f'*{ext}'):
                # Skip non-plate named files
                if img_path.stem in ['image', 'test', 'sample', 'car']:
                    # Use a default expected plate for generic filenames
                    expected_plate = "UNKNOWN"
                else:
                    # Use filename as expected plate (uppercase, no spaces)
                    expected_plate = img_path.stem.upper().replace(' ', '')
                
                images.append((img_path, expected_plate))
        
        return images
        
    def test_pass(self, test_name: str):
        """Mark test as passed"""
        print(f"{GREEN}✓ PASS{RESET}: {test_name}")
        self.passed += 1
        
    def test_fail(self, test_name: str, error: str):
        """Mark test as failed"""
        print(f"{RED}✗ FAIL{RESET}: {test_name}")
        print(f"  {RED}Error{RESET}: {error}")
        self.failed += 1
        
    def test_skip(self, test_name: str, reason: str):
        """Mark test as skipped"""
        print(f"{YELLOW}⊘ SKIP{RESET}: {test_name}")
        print(f"  {YELLOW}Reason{RESET}: {reason}")
        self.skipped += 1
    
    # ==================== TEST IMAGE DISCOVERY ====================
    
    def test_test_images_directory_exists(self):
        """Test that the test images directory exists"""
        try:
            assert self.test_images_dir.exists(), f"Test images directory not found: {self.test_images_dir}"
            assert self.test_images_dir.is_dir(), f"Path exists but is not a directory: {self.test_images_dir}"
            
            self.test_pass(f"Test images directory exists: {self.test_images_dir}")
        except AssertionError as e:
            self.test_fail("Test images directory check", str(e))
        except Exception as e:
            self.test_fail("Test images directory check", f"Unexpected error: {str(e)}")
    
    def test_discover_test_images(self):
        """Test discovery of test images"""
        try:
            if len(self.test_images) == 0:
                self.test_skip("Test image discovery", "No test images found in directory")
                return
            
            print(f"  {CYAN}Found {len(self.test_images)} test image(s):{RESET}")
            for img_path, expected_plate in self.test_images:
                print(f"    - {img_path.name} → Expected: {expected_plate}")
            
            self.test_pass(f"Discovered {len(self.test_images)} test image(s)")
        except Exception as e:
            self.test_fail("Test image discovery", f"Unexpected error: {str(e)}")
    
    # ==================== FAST ALPR BASIC TESTS ====================
    
    def test_fast_alpr_import(self):
        """Test that FastALPRANPR can be imported"""
        try:
            from services.cv_services.anpr.implementation import FastALPRANPR
            from services.cv_services.anpr.interfaces import ANPRResult
            
            self.test_pass("FastALPRANPR and ANPRResult import successfully")
        except ImportError as e:
            self.test_fail("FastALPRANPR import", f"Import error: {str(e)}")
        except Exception as e:
            self.test_fail("FastALPRANPR import", f"Unexpected error: {str(e)}")
    
    def test_fast_alpr_initialization(self):
        """Test FastALPRANPR initialization"""
        try:
            from services.cv_services.anpr.implementation import FastALPRANPR
            
            # Try to initialize (will fail if fast_alpr not installed)
            try:
                anpr = FastALPRANPR()
                
                # Test with custom models
                anpr2 = FastALPRANPR(
                    detector_model="yolo-v9-t-384-license-plate-end2end",
                    ocr_model="global-plates-mobile-vit-v2-model"
                )
                
                self.test_pass("FastALPRANPR initialization (fast_alpr available)")
            except RuntimeError as e:
                if "fast_alpr is not installed" in str(e):
                    self.test_skip("FastALPRANPR initialization", 
                                   "fast_alpr not installed (optional dependency)")
                else:
                    raise
        except Exception as e:
            self.test_fail("FastALPRANPR initialization", f"Unexpected error: {str(e)}")
    
    def test_anpr_result_structure(self):
        """Test ANPRResult structure"""
        try:
            from services.cv_services.anpr.interfaces import ANPRResult
            
            # Create a result manually
            result = ANPRResult(
                plate_text="TEST1234",
                confidence=0.95,
                bbox=(10, 20, 100, 50)
            )
            
            # Check all required fields
            assert hasattr(result, 'plate_text'), "Result missing plate_text"
            assert hasattr(result, 'confidence'), "Result missing confidence"
            assert hasattr(result, 'bbox'), "Result missing bbox"
            
            assert isinstance(result.plate_text, str), "plate_text is not string"
            assert isinstance(result.confidence, float), "confidence is not float"
            assert isinstance(result.bbox, tuple), "bbox is not tuple"
            assert len(result.bbox) == 4, "bbox doesn't have 4 elements"
            
            # Test with None bbox
            result2 = ANPRResult(plate_text="TEST", confidence=0.5)
            assert result2.bbox is None, "Default bbox should be None"
            
            self.test_pass("ANPRResult structure validation")
        except AssertionError as e:
            self.test_fail("ANPRResult structure", str(e))
        except Exception as e:
            self.test_fail("ANPRResult structure", f"Unexpected error: {str(e)}")
    
    # ==================== FAST ALPR IMAGE TESTS ====================
    
    def test_fast_alpr_with_all_images(self):
        """Test FastALPRANPR with all available test images"""
        if len(self.test_images) == 0:
            self.test_skip("FastALPRANPR all images", "No test images found")
            return
        
        try:
            from services.cv_services.anpr.implementation import FastALPRANPR
            
            # Try to initialize FastALPR
            try:
                anpr = FastALPRANPR()
            except RuntimeError as e:
                if "fast_alpr is not installed" in str(e):
                    self.test_skip("FastALPRANPR all images", 
                                   "fast_alpr not installed (optional dependency)")
                    return
                else:
                    raise
            
            print(f"\n  {CYAN}Testing {len(self.test_images)} image(s) with FastALPR:{RESET}")
            
            for img_path, expected_plate in self.test_images:
                try:
                    # Load image
                    with open(img_path, "rb") as f:
                        image_bytes = f.read()
                    
                    # Recognize plate
                    result = anpr.recognize_plate(image_bytes)
                    
                    # Validate result structure
                    assert result is not None, "Result is None"
                    assert hasattr(result, 'plate_text'), "Result missing plate_text"
                    assert hasattr(result, 'confidence'), "Result missing confidence"
                    assert isinstance(result.confidence, float), "Confidence is not float"
                    assert 0.0 <= result.confidence <= 1.0, "Confidence out of range"
                    
                    detected_plate = result.plate_text
                    
                    # Check if detection matches expected
                    if expected_plate == "UNKNOWN":
                        # Generic image, just check we got a result
                        if detected_plate:
                            print(f"    {GREEN}✓{RESET} {img_path.name}: Detected '{detected_plate}' (conf: {result.confidence:.2f})")
                        else:
                            print(f"    {YELLOW}⊘{RESET} {img_path.name}: No plate detected")
                    else:
                        # Named image, check if it matches expected
                        if detected_plate == expected_plate:
                            print(f"    {GREEN}✓{RESET} {img_path.name}: Correctly detected '{detected_plate}' (conf: {result.confidence:.2f})")
                        elif detected_plate:
                            print(f"    {YELLOW}≈{RESET} {img_path.name}: Detected '{detected_plate}', expected '{expected_plate}' (conf: {result.confidence:.2f})")
                        else:
                            print(f"    {RED}✗{RESET} {img_path.name}: No plate detected, expected '{expected_plate}'")
                    
                    # Check bbox if available
                    if result.bbox:
                        assert isinstance(result.bbox, tuple), "bbox is not tuple"
                        assert len(result.bbox) == 4, "bbox doesn't have 4 elements"
                        x, y, w, h = result.bbox
                        assert w > 0 and h > 0, f"Invalid bbox dimensions: {result.bbox}"
                
                except Exception as e:
                    print(f"    {RED}✗{RESET} {img_path.name}: Error - {str(e)}")
                    raise
            
            self.test_pass(f"FastALPRANPR tested with {len(self.test_images)} image(s)")
            
        except AssertionError as e:
            self.test_fail("FastALPRANPR all images", str(e))
        except Exception as e:
            self.test_fail("FastALPRANPR all images", f"Unexpected error: {str(e)}")
    
    # ==================== INTERFACE COMPLIANCE TESTS ====================
    
    def test_interface_compliance(self):
        """Test that FastALPRANPR follows IANPRService interface"""
        try:
            from services.cv_services.anpr.implementation import FastALPRANPR
            from services.cv_services.anpr.interfaces import IANPRService
            
            # Check FastALPRANPR
            assert issubclass(FastALPRANPR, IANPRService), \
                "FastALPRANPR doesn't implement IANPRService"
            
            # Try to create instance (may fail if fast_alpr not installed)
            try:
                anpr = FastALPRANPR()
                assert hasattr(anpr, 'recognize_plate'), \
                    "FastALPRANPR missing recognize_plate method"
                assert callable(anpr.recognize_plate), \
                    "recognize_plate is not callable in FastALPRANPR"
                
                self.test_pass("FastALPRANPR interface compliance")
            except RuntimeError as e:
                if "fast_alpr is not installed" in str(e):
                    # Can still check the class structure
                    assert hasattr(FastALPRANPR, 'recognize_plate'), \
                        "FastALPRANPR class missing recognize_plate method"
                    self.test_pass("FastALPRANPR interface compliance (class structure)")
                else:
                    raise
                    
        except AssertionError as e:
            self.test_fail("Interface compliance", str(e))
        except Exception as e:
            self.test_fail("Interface compliance", f"Unexpected error: {str(e)}")
    
    # ==================== INTEGRATION WITH BACKEND ====================
    
    def test_backend_integration_pattern(self):
        """Test the pattern used in backend_api/main.py for ANPR fallback"""
        try:
            from services.cv_services.anpr.implementation import SimpleRegexANPR
            from services.cv_services.anpr.interfaces import IANPRService, ANPRResult
            
            # This is the fallback pattern used in main.py when FastALPR is not available
            test_bytes = b"Test plate: UP32NN7654"
            
            # Fallback to SimpleRegexANPR
            fallback_anpr = SimpleRegexANPR()
            result = fallback_anpr.recognize_plate(test_bytes)
            plate_text = result.plate_text
            
            assert isinstance(plate_text, str), "plate_text should be string"
            assert len(plate_text) > 0, "plate_text should not be empty"
            assert isinstance(result, ANPRResult), "Result should be ANPRResult"
            
            self.test_pass("Backend integration fallback pattern")
        except AssertionError as e:
            self.test_fail("Backend integration", str(e))
        except Exception as e:
            self.test_fail("Backend integration", f"Unexpected error: {str(e)}")
    
    # ==================== RUN ALL TESTS ====================
    
    def run_all_tests(self):
        """Run all ANPR tests"""
        print(f"\n{BLUE}{'='*70}{RESET}")
        print(f"{BLUE}{'TESTING: ANPR Service (FastALPRANPR)':^70}{RESET}")
        print(f"{BLUE}{'='*70}{RESET}\n")
        
        print(f"{YELLOW}Test Image Discovery...{RESET}")
        self.test_test_images_directory_exists()
        self.test_discover_test_images()
        
        print(f"\n{YELLOW}FastALPRANPR Basic Tests...{RESET}")
        self.test_fast_alpr_import()
        self.test_fast_alpr_initialization()
        self.test_anpr_result_structure()
        
        print(f"\n{YELLOW}FastALPRANPR Image Recognition Tests...{RESET}")
        self.test_fast_alpr_with_all_images()
        
        print(f"\n{YELLOW}Interface Compliance Tests...{RESET}")
        self.test_interface_compliance()
        
        print(f"\n{YELLOW}Integration Tests...{RESET}")
        self.test_backend_integration_pattern()
        
        # Print summary
        print(f"\n{BLUE}{'='*70}{RESET}")
        print(f"{BLUE}{'TEST SUMMARY':^70}{RESET}")
        print(f"{BLUE}{'='*70}{RESET}\n")
        
        total = self.passed + self.failed
        print(f"  Total Tests: {total}")
        print(f"  {GREEN}Passed: {self.passed}{RESET}")
        print(f"  {RED}Failed: {self.failed}{RESET}")
        if self.skipped > 0:
            print(f"  {YELLOW}Skipped: {self.skipped}{RESET}")
        
        if self.failed > 0:
            print(f"\n{BLUE}{'='*70}{RESET}\n")
            print(f"{RED}✗ SOME TESTS FAILED ({self.passed}/{total}){RESET}")
            return False
        else:
            print(f"\n{BLUE}{'='*70}{RESET}\n")
            if self.skipped > 0:
                print(f"{GREEN}✓ ALL ACTIVE TESTS PASSED! ({self.passed}/{total}, {self.skipped} skipped){RESET}")
            else:
                print(f"{GREEN}✓ ALL TESTS PASSED! ({self.passed}/{total}){RESET}")
            return True


if __name__ == "__main__":
    suite = ANPRTestSuite()
    success = suite.run_all_tests()
    sys.exit(0 if success else 1)
