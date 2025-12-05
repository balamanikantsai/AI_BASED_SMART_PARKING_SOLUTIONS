"""
Comprehensive test suite for services/backend_api/app/main.py
Tests all FastAPI endpoints, exception handlers, and middleware
"""

import sys
import os
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root))
sys.path.insert(0, str(project_root / "services"))

import asyncio
from datetime import datetime
from unittest.mock import Mock, AsyncMock, patch, MagicMock
from io import BytesIO

from fastapi.testclient import TestClient
from fastapi import UploadFile

# Import the FastAPI app
from services.backend_api.app.main import app
from services.backend_api.app.domain.models import (
    Session, ParkingSlot, PlateNumber, FaceId, SessionStatus,
    Money, Currency
)
from services.backend_api.app.exceptions import (
    SessionNotFoundException, SlotNotFoundException,
    SlotNotAvailableException, PaymentFailedException
)


class TestMainAPI:
    """Test suite for main.py FastAPI endpoints"""
    
    def __init__(self):
        self.client = TestClient(app)
        self.test_results = {
            "passed": 0,
            "failed": 0,
            "errors": []
        }
    
    # ========================================================================
    # HELPER METHODS
    # ========================================================================
    
    def print_header(self, text):
        """Print colored header"""
        print(f"\n\033[96m{'='*70}\033[0m")
        print(f"\033[96m{text.center(70)}\033[0m")
        print(f"\033[96m{'='*70}\033[0m")
    
    def test_pass(self, test_name):
        """Mark test as passed"""
        self.test_results["passed"] += 1
        print(f"\033[92m✓ PASS\033[0m: {test_name}")
    
    def test_fail(self, test_name, error):
        """Mark test as failed"""
        self.test_results["failed"] += 1
        self.test_results["errors"].append(f"{test_name}: {error}")
        print(f"\033[91m✗ FAIL\033[0m: {test_name}")
        print(f"  \033[91mError: {error}\033[0m")
    
    def create_mock_session(self, session_id="test-session-123"):
        """Create a mock parking session"""
        return Session(
            session_id=session_id,
            plate_number=PlateNumber("ABC123"),
            driver_face_id=FaceId("driver-face-123"),
            status=SessionStatus.CREATED,
            start_timestamp=datetime.now()
        )
    
    def create_mock_slot(self, slot_id="A-101"):
        """Create a mock parking slot"""
        from services.backend_api.app.domain.models import SlotStatus
        return ParkingSlot(
            slot_id=slot_id,
            status=SlotStatus.AVAILABLE,
            is_accessible=False,
            has_ev_charging=False
        )
    
    # ========================================================================
    # HEALTH ENDPOINT TESTS
    # ========================================================================
    
    def test_health_endpoint(self):
        """Test GET /api/v1/health"""
        try:
            response = self.client.get("/api/v1/health")
            
            assert response.status_code == 200, f"Expected 200, got {response.status_code}"
            data = response.json()
            assert data["status"] == "ok", f"Expected status 'ok', got {data.get('status')}"
            assert "version" in data, "Response missing 'version' field"
            
            self.test_pass("Health endpoint returns OK status")
        except AssertionError as e:
            self.test_fail("Health endpoint", str(e))
        except Exception as e:
            self.test_fail("Health endpoint", f"Unexpected error: {str(e)}")
    
    # ========================================================================
    # ENTRY ENDPOINT TESTS
    # ========================================================================
    
    def test_entry_endpoint_success(self):
        """Test POST /api/v1/entry with valid data"""
        try:
            mock_session = self.create_mock_session()
            mock_qr = "telegram://connect?session=test-session-123"
            
            with patch('services.backend_api.app.main.get_service') as mock_get_service:
                mock_entry_service = AsyncMock()
                mock_entry_service.process_entry.return_value = (mock_session, mock_qr)
                mock_get_service.return_value = mock_entry_service
                
                response = self.client.post(
                    "/api/v1/entry",
                    json={
                        "plate_text": "ABC123",
                        "driver_face_id": "driver-face-123"
                    }
                )
                
                assert response.status_code == 200, f"Expected 200, got {response.status_code}"
                data = response.json()
                assert "session_id" in data, "Response missing 'session_id'"
                assert "qr_payload" in data, "Response missing 'qr_payload'"
                assert data["session_id"] == "test-session-123"
                
                self.test_pass("Entry endpoint with valid data")
        except AssertionError as e:
            self.test_fail("Entry endpoint valid data", str(e))
        except Exception as e:
            self.test_fail("Entry endpoint valid data", f"Unexpected error: {str(e)}")
    
    def test_entry_endpoint_invalid_plate(self):
        """Test POST /api/v1/entry with invalid plate number"""
        try:
            with patch('services.backend_api.app.main.get_service') as mock_get_service:
                mock_entry_service = AsyncMock()
                mock_entry_service.process_entry.side_effect = ValueError("Invalid plate number")
                mock_get_service.return_value = mock_entry_service
                
                response = self.client.post(
                    "/api/v1/entry",
                    json={
                        "plate_text": "",
                        "driver_face_id": "driver-face-123"
                    }
                )
                
                assert response.status_code == 400, f"Expected 400, got {response.status_code}"
                
                self.test_pass("Entry endpoint rejects invalid plate number")
        except AssertionError as e:
            self.test_fail("Entry endpoint invalid plate", str(e))
        except Exception as e:
            self.test_fail("Entry endpoint invalid plate", f"Unexpected error: {str(e)}")
    
    # ========================================================================
    # TELEGRAM CONNECT TESTS
    # ========================================================================
    
    def test_telegram_connect_success(self):
        """Test POST /api/v1/telegram/connect with valid session"""
        try:
            with patch('services.backend_api.app.main.get_service') as mock_get_service:
                mock_telegram_service = AsyncMock()
                mock_telegram_service.link_session.return_value = True
                mock_get_service.return_value = mock_telegram_service
                
                response = self.client.post(
                    "/api/v1/telegram/connect",
                    json={
                        "session_id": "test-session-123",
                        "telegram_user_id": "12345"
                    }
                )
                
                assert response.status_code == 200, f"Expected 200, got {response.status_code}"
                data = response.json()
                assert data["ok"] is True, "Expected 'ok' to be True"
                
                self.test_pass("Telegram connect with valid session")
        except AssertionError as e:
            self.test_fail("Telegram connect success", str(e))
        except Exception as e:
            self.test_fail("Telegram connect success", f"Unexpected error: {str(e)}")
    
    def test_telegram_connect_invalid_session(self):
        """Test POST /api/v1/telegram/connect with invalid session"""
        try:
            with patch('services.backend_api.app.main.get_service') as mock_get_service:
                mock_telegram_service = AsyncMock()
                mock_telegram_service.link_session.return_value = False
                mock_get_service.return_value = mock_telegram_service
                
                response = self.client.post(
                    "/api/v1/telegram/connect",
                    json={
                        "session_id": "invalid-session",
                        "telegram_user_id": "12345"
                    }
                )
                
                # Should raise SessionNotFoundException which returns 404
                assert response.status_code == 404, f"Expected 404, got {response.status_code}"
                
                self.test_pass("Telegram connect rejects invalid session")
        except AssertionError as e:
            self.test_fail("Telegram connect invalid session", str(e))
        except Exception as e:
            self.test_fail("Telegram connect invalid session", f"Unexpected error: {str(e)}")
    
    # ========================================================================
    # ALLOCATION ENDPOINT TESTS
    # ========================================================================
    
    def test_allocate_endpoint_success(self):
        """Test POST /api/v1/allocate with available slot"""
        try:
            mock_slot = self.create_mock_slot()
            
            with patch('services.backend_api.app.main.get_service') as mock_get_service:
                mock_allocation_service = AsyncMock()
                mock_allocation_service.allocate_slot.return_value = mock_slot
                mock_get_service.return_value = mock_allocation_service
                
                response = self.client.post(
                    "/api/v1/allocate",
                    json={
                        "session_id": "test-session-123",
                        "requires_accessibility": False,
                        "requires_ev_charging": False
                    }
                )
                
                assert response.status_code == 200, f"Expected 200, got {response.status_code}"
                data = response.json()
                assert "slot_id" in data, "Response missing 'slot_id'"
                assert data["slot_id"] == "A-101"
                
                self.test_pass("Allocate endpoint with available slot")
        except AssertionError as e:
            self.test_fail("Allocate endpoint success", str(e))
        except Exception as e:
            self.test_fail("Allocate endpoint success", f"Unexpected error: {str(e)}")
    
    def test_allocate_endpoint_no_slots(self):
        """Test POST /api/v1/allocate when no slots available"""
        try:
            with patch('services.backend_api.app.main.get_service') as mock_get_service:
                mock_allocation_service = AsyncMock()
                mock_allocation_service.allocate_slot.return_value = None
                mock_get_service.return_value = mock_allocation_service
                
                response = self.client.post(
                    "/api/v1/allocate",
                    json={
                        "session_id": "test-session-123"
                    }
                )
                
                # Should raise SlotNotAvailableException which returns 409
                assert response.status_code == 409, f"Expected 409, got {response.status_code}"
                
                self.test_pass("Allocate endpoint handles no available slots")
        except AssertionError as e:
            self.test_fail("Allocate endpoint no slots", str(e))
        except Exception as e:
            self.test_fail("Allocate endpoint no slots", f"Unexpected error: {str(e)}")
    
    # ========================================================================
    # OCCUPANCY UPDATE TESTS
    # ========================================================================
    
    def test_occupancy_update(self):
        """Test POST /api/v1/iot/occupancy"""
        try:
            response = self.client.post(
                "/api/v1/iot/occupancy",
                json={
                    "slot_id": "A-101",
                    "occupied": True
                }
            )
            
            assert response.status_code == 200, f"Expected 200, got {response.status_code}"
            data = response.json()
            assert data["ok"] is True, "Expected 'ok' to be True"
            
            self.test_pass("Occupancy update endpoint")
        except AssertionError as e:
            self.test_fail("Occupancy update", str(e))
        except Exception as e:
            self.test_fail("Occupancy update", f"Unexpected error: {str(e)}")
    
    # ========================================================================
    # SLOT VALIDATION TESTS
    # ========================================================================
    
    def test_validate_slot_correct(self):
        """Test POST /api/v1/validate/slot with correct plate"""
        try:
            with patch('services.backend_api.app.main.get_service') as mock_get_service:
                mock_validation_service = AsyncMock()
                mock_validation_service.validate_slot_occupancy.return_value = (True, "ABC123")
                mock_get_service.return_value = mock_validation_service
                
                response = self.client.post(
                    "/api/v1/validate/slot",
                    json={
                        "slot_id": "A-101",
                        "plate_text": "ABC123"
                    }
                )
                
                assert response.status_code == 200, f"Expected 200, got {response.status_code}"
                data = response.json()
                assert data["is_correct"] is True, "Expected is_correct to be True"
                assert data["expected_plate"] == "ABC123"
                
                self.test_pass("Validate slot with correct plate")
        except AssertionError as e:
            self.test_fail("Validate slot correct", str(e))
        except Exception as e:
            self.test_fail("Validate slot correct", f"Unexpected error: {str(e)}")
    
    def test_validate_slot_incorrect(self):
        """Test POST /api/v1/validate/slot with incorrect plate"""
        try:
            with patch('services.backend_api.app.main.get_service') as mock_get_service:
                mock_validation_service = AsyncMock()
                mock_validation_service.validate_slot_occupancy.return_value = (False, "ABC123")
                mock_get_service.return_value = mock_validation_service
                
                response = self.client.post(
                    "/api/v1/validate/slot",
                    json={
                        "slot_id": "A-101",
                        "plate_text": "XYZ789"
                    }
                )
                
                assert response.status_code == 200, f"Expected 200, got {response.status_code}"
                data = response.json()
                assert data["is_correct"] is False, "Expected is_correct to be False"
                assert data["expected_plate"] == "ABC123"
                
                self.test_pass("Validate slot with incorrect plate")
        except AssertionError as e:
            self.test_fail("Validate slot incorrect", str(e))
        except Exception as e:
            self.test_fail("Validate slot incorrect", f"Unexpected error: {str(e)}")
    
    # ========================================================================
    # SECURITY FACES TESTS
    # ========================================================================
    
    def test_security_faces_registration(self):
        """Test POST /api/v1/security/faces"""
        try:
            with patch('services.backend_api.app.main.get_service') as mock_get_service:
                mock_security_service = AsyncMock()
                mock_security_service.register_authorized_faces.return_value = True
                mock_get_service.return_value = mock_security_service
                
                response = self.client.post(
                    "/api/v1/security/faces",
                    json={
                        "session_id": "test-session-123",
                        "face_ids": ["face-1", "face-2"]
                    }
                )
                
                assert response.status_code == 200, f"Expected 200, got {response.status_code}"
                data = response.json()
                assert data["ok"] is True, "Expected 'ok' to be True"
                
                self.test_pass("Security faces registration")
        except AssertionError as e:
            self.test_fail("Security faces registration", str(e))
        except Exception as e:
            self.test_fail("Security faces registration", f"Unexpected error: {str(e)}")
    
    # ========================================================================
    # EXIT START TESTS
    # ========================================================================
    
    def test_exit_start_success(self):
        """Test POST /api/v1/exit/start with valid session"""
        try:
            mock_session = self.create_mock_session()
            mock_session.status = SessionStatus.PARKED
            billing_amount = Money(amount_cents=5000, currency=Currency.INR)
            
            with patch('services.backend_api.app.main.get_service') as mock_get_service:
                # Mock session repository
                mock_session_repo = AsyncMock()
                mock_session_repo.get_by_id.return_value = mock_session
                mock_session_repo.update.return_value = None
                
                # Mock billing service
                mock_billing_service = AsyncMock()
                mock_billing_service.calculate_parking_fee.return_value = billing_amount
                mock_billing_service.generate_payment_link.return_value = (
                    "upi://pay?...", "https://payment.link"
                )
                
                def service_resolver(interface):
                    from services.backend_api.app.repositories.interfaces import ISessionRepository
                    from services.backend_api.app.services.interfaces import IBillingService
                    
                    if interface == ISessionRepository:
                        return mock_session_repo
                    elif interface == IBillingService:
                        return mock_billing_service
                    return AsyncMock()
                
                mock_get_service.side_effect = service_resolver
                
                response = self.client.post(
                    "/api/v1/exit/start",
                    json={"session_id": "test-session-123"}
                )
                
                assert response.status_code == 200, f"Expected 200, got {response.status_code}"
                data = response.json()
                assert "amount_cents" in data, "Response missing 'amount_cents'"
                assert data["amount_cents"] == 5000
                assert "payment_qr_payload" in data
                
                self.test_pass("Exit start with valid session")
        except AssertionError as e:
            self.test_fail("Exit start success", str(e))
        except Exception as e:
            self.test_fail("Exit start success", f"Unexpected error: {str(e)}")
    
    def test_exit_start_session_not_found(self):
        """Test POST /api/v1/exit/start with non-existent session"""
        try:
            with patch('services.backend_api.app.main.get_service') as mock_get_service:
                mock_session_repo = AsyncMock()
                mock_session_repo.get_by_id.return_value = None
                
                def service_resolver(interface):
                    from services.backend_api.app.repositories.interfaces import ISessionRepository
                    if interface == ISessionRepository:
                        return mock_session_repo
                    return AsyncMock()
                
                mock_get_service.side_effect = service_resolver
                
                response = self.client.post(
                    "/api/v1/exit/start",
                    json={"session_id": "non-existent"}
                )
                
                assert response.status_code == 404, f"Expected 404, got {response.status_code}"
                
                self.test_pass("Exit start rejects non-existent session")
        except AssertionError as e:
            self.test_fail("Exit start session not found", str(e))
        except Exception as e:
            self.test_fail("Exit start session not found", f"Unexpected error: {str(e)}")
    
    # ========================================================================
    # EXIT VERIFY TESTS
    # ========================================================================
    
    def test_exit_verify_authorized(self):
        """Test POST /api/v1/exit/verify with authorized face"""
        try:
            with patch('services.backend_api.app.main.get_service') as mock_get_service:
                mock_security_service = AsyncMock()
                mock_security_service.verify_face_authorization.return_value = (True, False)
                mock_get_service.return_value = mock_security_service
                
                response = self.client.post(
                    "/api/v1/exit/verify",
                    json={
                        "session_id": "test-session-123",
                        "driver_face_id": "face-123"
                    }
                )
                
                assert response.status_code == 200, f"Expected 200, got {response.status_code}"
                data = response.json()
                assert data["allowed"] is True, "Expected allowed to be True"
                assert data["requires_owner_approval"] is False
                
                self.test_pass("Exit verify with authorized face")
        except AssertionError as e:
            self.test_fail("Exit verify authorized", str(e))
        except Exception as e:
            self.test_fail("Exit verify authorized", f"Unexpected error: {str(e)}")
    
    def test_exit_verify_unauthorized(self):
        """Test POST /api/v1/exit/verify with unauthorized face"""
        try:
            with patch('services.backend_api.app.main.get_service') as mock_get_service:
                mock_security_service = AsyncMock()
                mock_security_service.verify_face_authorization.return_value = (False, True)
                mock_get_service.return_value = mock_security_service
                
                response = self.client.post(
                    "/api/v1/exit/verify",
                    json={
                        "session_id": "test-session-123",
                        "driver_face_id": "unknown-face"
                    }
                )
                
                assert response.status_code == 200, f"Expected 200, got {response.status_code}"
                data = response.json()
                assert data["allowed"] is False, "Expected allowed to be False"
                assert data["requires_owner_approval"] is True
                
                self.test_pass("Exit verify with unauthorized face")
        except AssertionError as e:
            self.test_fail("Exit verify unauthorized", str(e))
        except Exception as e:
            self.test_fail("Exit verify unauthorized", f"Unexpected error: {str(e)}")
    
    # ========================================================================
    # PAYMENT CONFIRM TESTS
    # ========================================================================
    
    def test_payment_confirm_success(self):
        """Test POST /api/v1/payment/confirm with successful payment"""
        try:
            with patch('services.backend_api.app.main.get_service') as mock_get_service:
                mock_payment_service = AsyncMock()
                mock_payment_service.process_payment.return_value = True
                mock_get_service.return_value = mock_payment_service
                
                response = self.client.post(
                    "/api/v1/payment/confirm",
                    json={
                        "session_id": "test-session-123",
                        "status": "SUCCESS"
                    }
                )
                
                assert response.status_code == 200, f"Expected 200, got {response.status_code}"
                data = response.json()
                assert data["ok"] is True, "Expected 'ok' to be True"
                
                self.test_pass("Payment confirm with success status")
        except AssertionError as e:
            self.test_fail("Payment confirm success", str(e))
        except Exception as e:
            self.test_fail("Payment confirm success", f"Unexpected error: {str(e)}")
    
    def test_payment_confirm_failed(self):
        """Test POST /api/v1/payment/confirm with failed payment"""
        try:
            with patch('services.backend_api.app.main.get_service') as mock_get_service:
                mock_payment_service = AsyncMock()
                mock_payment_service.process_payment.return_value = False
                mock_get_service.return_value = mock_payment_service
                
                response = self.client.post(
                    "/api/v1/payment/confirm",
                    json={
                        "session_id": "test-session-123",
                        "status": "FAILED"
                    }
                )
                
                # Should raise PaymentFailedException
                assert response.status_code in [400, 500], f"Expected 400 or 500, got {response.status_code}"
                
                self.test_pass("Payment confirm handles failed payment")
        except AssertionError as e:
            self.test_fail("Payment confirm failed", str(e))
        except Exception as e:
            self.test_fail("Payment confirm failed", f"Unexpected error: {str(e)}")
    
    # ========================================================================
    # FACE ENDPOINTS TESTS (Integration with CV Services)
    # ========================================================================
    
    def test_face_verify_endpoint(self):
        """Test POST /api/v1/face/verify"""
        try:
            # Create mock image files
            image_a = BytesIO(b"fake_image_data_a")
            image_b = BytesIO(b"fake_image_data_b")
            
            with patch('services.backend_api.app.main.get_service') as mock_get_service:
                mock_face_service = Mock()
                mock_face_service.extract_embedding.return_value = b"embedding_data"
                mock_face_service.compare_embeddings.return_value = Mock(
                    is_match=True, score=0.92, distance=123, threshold=400
                )
                mock_face_service.face_id.side_effect = ["face-id-a", "face-id-b"]
                mock_get_service.return_value = mock_face_service
                
                response = self.client.post(
                    "/api/v1/face/verify",
                    files={
                        "image_a": ("test_a.jpg", image_a, "image/jpeg"),
                        "image_b": ("test_b.jpg", image_b, "image/jpeg")
                    }
                )
                
                assert response.status_code == 200, f"Expected 200, got {response.status_code}"
                data = response.json()
                assert "is_match" in data, "Response missing 'is_match'"
                assert "score" in data, "Response missing 'score'"
                
                self.test_pass("Face verify endpoint")
        except AssertionError as e:
            self.test_fail("Face verify endpoint", str(e))
        except Exception as e:
            self.test_fail("Face verify endpoint", f"Unexpected error: {str(e)}")
    
    def test_face_register_endpoint(self):
        """Test POST /api/v1/face/register"""
        try:
            image = BytesIO(b"fake_image_data")
            
            with patch('services.backend_api.app.main.get_service') as mock_get_service:
                mock_face_service = Mock()
                mock_face_service.register_face.return_value = "face-id-123"
                mock_get_service.return_value = mock_face_service
                
                response = self.client.post(
                    "/api/v1/face/register",
                    files={"image": ("test.jpg", image, "image/jpeg")},
                    data={"subject_id": "user-123"}
                )
                
                assert response.status_code == 200, f"Expected 200, got {response.status_code}"
                data = response.json()
                assert "face_id" in data, "Response missing 'face_id'"
                assert data["face_id"] == "face-id-123"
                
                self.test_pass("Face register endpoint")
        except AssertionError as e:
            self.test_fail("Face register endpoint", str(e))
        except Exception as e:
            self.test_fail("Face register endpoint", f"Unexpected error: {str(e)}")
    
    def test_face_search_endpoint(self):
        """Test POST /api/v1/face/search"""
        try:
            image = BytesIO(b"fake_image_data")
            
            with patch('services.backend_api.app.main.get_service') as mock_get_service:
                mock_face_service = Mock()
                mock_face_service.compare_face.return_value = [
                    {"face_id": "face-1", "subject_id": "user-1", "distance": 100, "score": 0.95},
                    {"face_id": "face-2", "subject_id": "user-2", "distance": 200, "score": 0.85}
                ]
                mock_get_service.return_value = mock_face_service
                
                response = self.client.post(
                    "/api/v1/face/search",
                    files={"image": ("test.jpg", image, "image/jpeg")},
                    params={"top_k": 3}
                )
                
                assert response.status_code == 200, f"Expected 200, got {response.status_code}"
                data = response.json()
                assert "matches" in data, "Response missing 'matches'"
                assert len(data["matches"]) == 2
                
                self.test_pass("Face search endpoint")
        except AssertionError as e:
            self.test_fail("Face search endpoint", str(e))
        except Exception as e:
            self.test_fail("Face search endpoint", f"Unexpected error: {str(e)}")
    
    def test_face_detect_endpoint(self):
        """Test POST /api/v1/face/detect"""
        try:
            image = BytesIO(b"fake_image_data")
            
            with patch('services.backend_api.app.main.get_service') as mock_get_service:
                mock_face_service = Mock()
                # Create proper box and face objects
                mock_box = Mock()
                mock_box.x1 = 10
                mock_box.y1 = 20
                mock_box.x2 = 100
                mock_box.y2 = 120
                mock_box.score = 0.99
                
                mock_face = Mock()
                mock_face.box = mock_box
                mock_face.landmarks = {"left_eye": [30, 40], "right_eye": [70, 40]}  # Dict, not list
                
                mock_face_service.get_faces.return_value = [mock_face]
                mock_get_service.return_value = mock_face_service
                
                response = self.client.post(
                    "/api/v1/face/detect",
                    files={"image": ("test.jpg", image, "image/jpeg")}
                )
                
                if response.status_code != 200:
                    print(f"\n   DEBUG: Face detect returned {response.status_code}")
                    print(f"   DEBUG: Response body: {response.text}")
                
                assert response.status_code == 200, f"Expected 200, got {response.status_code}"
                data = response.json()
                assert "faces" in data, "Response missing 'faces'"
                assert len(data["faces"]) == 1
                
                self.test_pass("Face detect endpoint")
        except AssertionError as e:
            self.test_fail("Face detect endpoint", str(e))
        except Exception as e:
            self.test_fail("Face detect endpoint", f"Unexpected error: {str(e)}")
    
    def test_face_check_endpoint(self):
        """Test POST /api/v1/face/check"""
        try:
            image = BytesIO(b"fake_image_data")
            
            with patch('services.backend_api.app.main.get_service') as mock_get_service:
                mock_face_service = Mock()
                mock_face_service.is_face_registered_in_db.return_value = {
                    "matched": True,  # Changed from 'is_registered'
                    "subject_id": "user-123",
                    "distance": 150.0
                }
                mock_get_service.return_value = mock_face_service
                
                response = self.client.post(
                    "/api/v1/face/check",
                    files={"image": ("test.jpg", image, "image/jpeg")},
                    params={"threshold": 0.4}
                )
                
                if response.status_code != 200:
                    print(f"\n   DEBUG: Face check returned {response.status_code}")
                    print(f"   DEBUG: Response body: {response.text}")
                
                assert response.status_code == 200, f"Expected 200, got {response.status_code}"
                data = response.json()
                assert "matched" in data, "Response missing 'matched'"
                assert data["matched"] is True
                
                self.test_pass("Face check endpoint")
        except AssertionError as e:
            self.test_fail("Face check endpoint", str(e))
        except Exception as e:
            self.test_fail("Face check endpoint", f"Unexpected error: {str(e)}")
    
    # ========================================================================
    # ENTRY VIA IMAGE TEST
    # ========================================================================
    
    def test_entry_via_image_endpoint(self):
        """Test POST /api/v1/entry/image with image upload"""
        try:
            image = BytesIO(b"fake_image_data")
            mock_session = self.create_mock_session()
            mock_qr = "telegram://connect?session=test-session-123"
            
            with patch('services.backend_api.app.main.get_service') as mock_get_service:
                mock_entry_service = AsyncMock()
                mock_entry_service.process_entry.return_value = (mock_session, mock_qr)
                
                # Mock both the primary service and fallback
                def get_service_side_effect(service_type):
                    from cv_services.anpr.interfaces import IANPRService
                    if service_type == IANPRService:
                        # Trigger exception to test fallback
                        raise Exception("ANPR service not available")
                    return mock_entry_service
                
                mock_get_service.side_effect = get_service_side_effect
                
                # Patch the fallback SimpleRegexANPR
                from cv_services.anpr.interfaces import ANPRResult
                with patch('cv_services.anpr.implementation.SimpleRegexANPR') as mock_anpr_class:
                    mock_anpr_instance = Mock()
                    mock_anpr_instance.recognize_plate.return_value = ANPRResult(plate_text="ABC123", confidence=0.7)
                    mock_anpr_class.return_value = mock_anpr_instance
                    
                    response = self.client.post(
                        "/api/v1/entry/image",
                        files={"file": ("car.jpg", image, "image/jpeg")}
                    )
                    
                    assert response.status_code == 200, f"Expected 200, got {response.status_code}"
                    data = response.json()
                    assert "session_id" in data, "Response missing 'session_id'"
                    assert "qr_payload" in data, "Response missing 'qr_payload'"
                    
                    self.test_pass("Entry via image upload endpoint")
        except AssertionError as e:
            self.test_fail("Entry via image endpoint", str(e))
        except Exception as e:
            self.test_fail("Entry via image endpoint", f"Unexpected error: {str(e)}")
    
    # ========================================================================
    # TEST RUNNER
    # ========================================================================
    
    def run_all_tests(self):
        """Run all tests and display results"""
        self.print_header("TESTING: services/backend_api/app/main.py")
        
        print("\n\033[93mRunning Health Endpoint Tests...\033[0m")
        self.test_health_endpoint()
        
        print("\n\033[93mRunning Entry Endpoint Tests...\033[0m")
        self.test_entry_endpoint_success()
        self.test_entry_endpoint_invalid_plate()
        
        print("\n\033[93mRunning Telegram Connect Tests...\033[0m")
        self.test_telegram_connect_success()
        self.test_telegram_connect_invalid_session()
        
        print("\n\033[93mRunning Allocation Tests...\033[0m")
        self.test_allocate_endpoint_success()
        self.test_allocate_endpoint_no_slots()
        
        print("\n\033[93mRunning IoT Occupancy Tests...\033[0m")
        self.test_occupancy_update()
        
        print("\n\033[93mRunning Slot Validation Tests...\033[0m")
        self.test_validate_slot_correct()
        self.test_validate_slot_incorrect()
        
        print("\n\033[93mRunning Security Tests...\033[0m")
        self.test_security_faces_registration()
        
        print("\n\033[93mRunning Exit Start Tests...\033[0m")
        self.test_exit_start_success()
        self.test_exit_start_session_not_found()
        
        print("\n\033[93mRunning Exit Verify Tests...\033[0m")
        self.test_exit_verify_authorized()
        self.test_exit_verify_unauthorized()
        
        print("\n\033[93mRunning Payment Tests...\033[0m")
        self.test_payment_confirm_success()
        self.test_payment_confirm_failed()
        
        print("\n\033[93mRunning Face Recognition Tests...\033[0m")
        self.test_face_verify_endpoint()
        self.test_face_register_endpoint()
        self.test_face_search_endpoint()
        self.test_face_detect_endpoint()
        self.test_face_check_endpoint()
        
        print("\n\033[93mRunning Entry Image Tests...\033[0m")
        self.test_entry_via_image_endpoint()
        
        # Print summary
        self.print_summary()
    
    def print_summary(self):
        """Print test summary"""
        total = self.test_results["passed"] + self.test_results["failed"]
        
        print(f"\n\033[96m{'='*70}\033[0m")
        print(f"\033[96m{'TEST SUMMARY'.center(70)}\033[0m")
        print(f"\033[96m{'='*70}\033[0m")
        
        print(f"\n  Total Tests: {total}")
        print(f"  \033[92mPassed: {self.test_results['passed']}\033[0m")
        print(f"  \033[91mFailed: {self.test_results['failed']}\033[0m")
        
        if self.test_results["failed"] > 0:
            print(f"\n\033[91mFailed Tests:\033[0m")
            for error in self.test_results["errors"]:
                print(f"  - {error}")
        
        print(f"\n\033[96m{'='*70}\033[0m")
        
        if self.test_results["failed"] == 0:
            print(f"\n\033[92m✓ ALL TESTS PASSED! ({total}/{total})\033[0m\n")
        else:
            print(f"\n\033[91m✗ SOME TESTS FAILED ({self.test_results['passed']}/{total})\033[0m\n")


if __name__ == "__main__":
    tester = TestMainAPI()
    tester.run_all_tests()
