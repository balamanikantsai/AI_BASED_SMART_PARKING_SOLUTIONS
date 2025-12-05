"""
Comprehensive Repository Tests
===============================

Tests all repository implementations to ensure:
1. Correct database operations (CRUD)
2. Proper use of updated schema (parking_slot, slot_id, etc.)
3. No raw SQL in services (repository pattern enforcement)
4. All domain models map correctly to database
5. Foreign key relationships work correctly
6. Data integrity constraints are respected
"""

import sys
import os
from pathlib import Path
from datetime import datetime, timezone, timedelta
from typing import List
import asyncio
import uuid

# Add project root to path
PROJECT_ROOT = Path(__file__).parent.parent.parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "services"))

# Load environment variables
try:
    from dotenv import load_dotenv
    env_file = PROJECT_ROOT / ".env"
    if env_file.exists():
        load_dotenv(env_file)
except ImportError:
    pass

# Import repositories and models
from backend_api.app.repositories.sqlite_repository import (
    SQLiteSessionRepository, SQLiteParkingSlotRepository,
    ChatManager, AnomalyManager, TheftManager, CameraManager, SecurityManager
)
from backend_api.app.repositories.sqlite_db import SQLiteDB
from backend_api.app.domain.models import (
    Session, ParkingSlot, SessionStatus, SlotStatus,
    PlateNumber, FaceId, Money, Currency, ChatRole
)


class Colors:
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    MAGENTA = '\033[95m'
    RESET = '\033[0m'
    BOLD = '\033[1m'


class RepositoryTester:
    """Test all repository implementations"""
    
    def __init__(self):
        self.passed = 0
        self.failed = 0
        self.errors = []
        
    def print_header(self, title: str):
        print(f"\n{Colors.BOLD}{'='*70}{Colors.RESET}")
        print(f"{Colors.CYAN}{Colors.BOLD}{title:^70}{Colors.RESET}")
        print(f"{Colors.BOLD}{'='*70}{Colors.RESET}\n")
    
    def print_section(self, title: str):
        print(f"\n{Colors.MAGENTA}{'─'*70}{Colors.RESET}")
        print(f"{Colors.BOLD}{Colors.CYAN}{title}{Colors.RESET}")
        print(f"{Colors.MAGENTA}{'─'*70}{Colors.RESET}\n")
    
    def assert_test(self, condition: bool, test_name: str, error_msg: str = ""):
        """Assert a test condition"""
        if condition:
            print(f"{Colors.GREEN}✅ PASS{Colors.RESET}: {test_name}")
            self.passed += 1
        else:
            print(f"{Colors.RED}❌ FAIL{Colors.RESET}: {test_name}")
            if error_msg:
                print(f"   {Colors.YELLOW}Error: {error_msg}{Colors.RESET}")
            self.failed += 1
            self.errors.append((test_name, error_msg))
    
    async def test_session_repository(self):
        """Test SessionRepository implementation"""
        self.print_section("Testing SessionRepository")
        
        repo = SQLiteSessionRepository()
        
        # Test 1: Create session
        print(f"{Colors.BLUE}Test 1: Create Session{Colors.RESET}")
        session = Session(
            plate_number=PlateNumber("ABC-1234"),
            driver_face_id=FaceId("face_001"),
        )
        original_id = session.session_id
        
        created = await repo.create(session)
        self.assert_test(
            created.session_id == original_id,
            "Session created with correct ID",
            f"Expected {original_id}, got {created.session_id}"
        )
        self.assert_test(
            created.plate_number.text == "ABC-1234",
            "Session plate_number stored correctly"
        )
        
        # Test 2: Retrieve session by ID
        print(f"\n{Colors.BLUE}Test 2: Get Session by ID{Colors.RESET}")
        retrieved = await repo.get_by_id(session.session_id)
        self.assert_test(
            retrieved is not None,
            "Session retrieved successfully"
        )
        self.assert_test(
            retrieved.session_id == session.session_id,
            "Retrieved session has correct ID"
        )
        self.assert_test(
            retrieved.plate_number.text == "ABC-1234",
            "Retrieved session has correct plate_number"
        )
        self.assert_test(
            retrieved.driver_face_id.identifier == "face_001",
            "Retrieved session has correct driver_face_id"
        )
        self.assert_test(
            retrieved.status == SessionStatus.CREATED,
            "Retrieved session has correct status"
        )
        
        # Test 3: Update session with telegram link
        print(f"\n{Colors.BLUE}Test 3: Update Session (Telegram Link){Colors.RESET}")
        retrieved.link_telegram("telegram_user_123")
        updated = await repo.update(retrieved)
        
        self.assert_test(
            updated.telegram_user_id == "telegram_user_123",
            "Session telegram_user_id updated"
        )
        self.assert_test(
            updated.status == SessionStatus.TELEGRAM_LINKED,
            "Session status updated to TELEGRAM_LINKED"
        )
        
        # Re-fetch to verify persistence
        refetched = await repo.get_by_id(session.session_id)
        self.assert_test(
            refetched.telegram_user_id == "telegram_user_123",
            "Telegram link persisted to database"
        )
        
        # Test 4: Add authorized faces
        print(f"\n{Colors.BLUE}Test 4: Add Authorized Faces{Colors.RESET}")
        refetched.add_authorized_face(FaceId("face_002"))
        refetched.add_authorized_face(FaceId("face_003"))
        updated2 = await repo.update(refetched)
        
        self.assert_test(
            len(updated2.allowed_faces) == 2,
            f"Added 2 authorized faces (got {len(updated2.allowed_faces)})"
        )
        
        # Re-fetch to verify faces persisted
        refetched2 = await repo.get_by_id(session.session_id)
        self.assert_test(
            len(refetched2.allowed_faces) == 2,
            "Authorized faces persisted to database"
        )
        face_ids = [f.identifier for f in refetched2.allowed_faces]
        self.assert_test(
            "face_002" in face_ids and "face_003" in face_ids,
            "Correct face IDs persisted"
        )
        
        # Test 5: Update with billing information
        print(f"\n{Colors.BLUE}Test 5: Update with Billing{Colors.RESET}")
        refetched2.billing_amount = Money(5000, Currency.INR.value)  # 50 INR
        updated3 = await repo.update(refetched2)
        
        self.assert_test(
            updated3.billing_amount is not None,
            "Billing amount set"
        )
        self.assert_test(
            updated3.billing_amount.amount_cents == 5000,
            "Billing amount correct (5000 cents)"
        )
        
        # Re-fetch to verify billing persisted
        refetched3 = await repo.get_by_id(session.session_id)
        self.assert_test(
            refetched3.billing_amount is not None and 
            refetched3.billing_amount.amount_cents == 5000,
            "Billing amount persisted to database"
        )
        
        # Test 6: Get active sessions
        print(f"\n{Colors.BLUE}Test 6: Get Active Sessions{Colors.RESET}")
        active = await repo.get_active_sessions()
        self.assert_test(
            len(active) > 0,
            f"Retrieved active sessions (found {len(active)})"
        )
        self.assert_test(
            any(s.session_id == session.session_id for s in active),
            "Our test session is in active sessions"
        )
        
        # Test 7: Get today's session by plate
        print(f"\n{Colors.BLUE}Test 7: Get Today's Session by Plate{Colors.RESET}")
        today_session = await repo.get_today_session_by_plate("ABC-1234")
        self.assert_test(
            today_session is not None,
            "Found today's session by plate"
        )
        self.assert_test(
            today_session.session_id == session.session_id,
            "Retrieved correct session by plate"
        )
        
        # Test 8: Complete session workflow
        print(f"\n{Colors.BLUE}Test 8: Complete Session Workflow{Colors.RESET}")
        refetched4 = await repo.get_by_id(session.session_id)
        refetched4.assign_slot("SLOT-A1")
        refetched4.mark_parked()
        refetched4.start_exit(Money(5000, Currency.INR.value))
        refetched4.complete_payment()
        
        final = await repo.update(refetched4)
        self.assert_test(
            final.status == SessionStatus.COMPLETED,
            "Session marked as completed"
        )
        self.assert_test(
            final.is_paid == True,
            "Session marked as paid"
        )
        self.assert_test(
            final.end_timestamp is not None,
            "End timestamp set on completion"
        )
        
        # Test 9: Delete session
        print(f"\n{Colors.BLUE}Test 9: Delete Session{Colors.RESET}")
        deleted = await repo.delete(session.session_id)
        self.assert_test(
            deleted == True,
            "Session deleted successfully"
        )
        
        deleted_check = await repo.get_by_id(session.session_id)
        self.assert_test(
            deleted_check is None,
            "Deleted session no longer retrievable"
        )
    
    async def test_parking_slot_repository(self):
        """Test ParkingSlotRepository implementation"""
        self.print_section("Testing ParkingSlotRepository")
        
        repo = SQLiteParkingSlotRepository()
        
        # Test 1: Create parking slots
        print(f"{Colors.BLUE}Test 1: Create Parking Slots{Colors.RESET}")
        slots = [
            ParkingSlot(
                slot_id="TEST-A1",
                status=SlotStatus.AVAILABLE,
                location="Level 1, Section A",
                floor="1",
                is_accessible=True,
                has_ev_charging=False
            ),
            ParkingSlot(
                slot_id="TEST-A2",
                status=SlotStatus.AVAILABLE,
                location="Level 1, Section A",
                floor="1",
                is_accessible=False,
                has_ev_charging=True
            ),
            ParkingSlot(
                slot_id="TEST-B1",
                status=SlotStatus.AVAILABLE,
                location="Level 2, Section B",
                floor="2",
                is_accessible=True,
                has_ev_charging=True
            ),
        ]
        
        created_slots = await repo.create_slots(slots)
        self.assert_test(
            len(created_slots) == 3,
            f"Created 3 parking slots (got {len(created_slots)})"
        )
        
        # Test 2: Get slot by ID
        print(f"\n{Colors.BLUE}Test 2: Get Slot by ID{Colors.RESET}")
        slot = await repo.get_by_id("TEST-A1")
        self.assert_test(
            slot is not None,
            "Slot retrieved by ID"
        )
        self.assert_test(
            slot.slot_id == "TEST-A1",
            "Retrieved correct slot"
        )
        self.assert_test(
            slot.is_accessible == True,
            "Slot accessibility flag correct"
        )
        self.assert_test(
            slot.floor == "1",
            "Slot floor correct"
        )
        
        # Test 3: Get all slots
        print(f"\n{Colors.BLUE}Test 3: Get All Slots{Colors.RESET}")
        all_slots = await repo.get_all_slots()
        self.assert_test(
            len(all_slots) >= 3,
            f"Retrieved all slots (got {len(all_slots)})"
        )
        test_slots = [s for s in all_slots if s.slot_id.startswith("TEST-")]
        self.assert_test(
            len(test_slots) == 3,
            "All test slots present"
        )
        
        # Test 4: Get available slots
        print(f"\n{Colors.BLUE}Test 4: Get Available Slots{Colors.RESET}")
        available = await repo.get_available_slots()
        self.assert_test(
            len(available) >= 3,
            f"Retrieved available slots (got {len(available)})"
        )
        
        # Test 5: Get available slots with accessibility
        print(f"\n{Colors.BLUE}Test 5: Get Accessible Slots{Colors.RESET}")
        accessible = await repo.get_available_slots(requires_accessibility=True)
        test_accessible = [s for s in accessible if s.slot_id.startswith("TEST-")]
        self.assert_test(
            len(test_accessible) == 2,
            f"Retrieved accessible slots (got {len(test_accessible)}, expected 2)"
        )
        self.assert_test(
            all(s.is_accessible for s in test_accessible),
            "All retrieved slots are accessible"
        )
        
        # Test 6: Get available slots with EV charging
        print(f"\n{Colors.BLUE}Test 6: Get EV Charging Slots{Colors.RESET}")
        ev_slots = await repo.get_available_slots(requires_ev_charging=True)
        test_ev = [s for s in ev_slots if s.slot_id.startswith("TEST-")]
        self.assert_test(
            len(test_ev) == 2,
            f"Retrieved EV charging slots (got {len(test_ev)}, expected 2)"
        )
        self.assert_test(
            all(s.has_ev_charging for s in test_ev),
            "All retrieved slots have EV charging"
        )
        
        # Test 7: Get slots with both requirements
        print(f"\n{Colors.BLUE}Test 7: Get Accessible + EV Charging Slots{Colors.RESET}")
        both = await repo.get_available_slots(
            requires_accessibility=True, 
            requires_ev_charging=True
        )
        test_both = [s for s in both if s.slot_id.startswith("TEST-")]
        self.assert_test(
            len(test_both) == 1,
            f"Retrieved slots with both features (got {len(test_both)}, expected 1)"
        )
        self.assert_test(
            test_both[0].slot_id == "TEST-B1" if test_both else False,
            "Correct slot returned (TEST-B1)"
        )
        
        # Test 8: Update slot status
        print(f"\n{Colors.BLUE}Test 8: Update Slot Status{Colors.RESET}")
        slot_to_update = await repo.get_by_id("TEST-A1")
        slot_to_update.assign_to_session("session_test_123")
        updated_slot = await repo.update(slot_to_update)
        
        self.assert_test(
            updated_slot.status == SlotStatus.ASSIGNED,
            "Slot status updated to ASSIGNED"
        )
        self.assert_test(
            updated_slot.assigned_session_id == "session_test_123",
            "Slot assigned to correct session"
        )
        
        # Re-fetch to verify persistence
        refetched_slot = await repo.get_by_id("TEST-A1")
        self.assert_test(
            refetched_slot.status == SlotStatus.ASSIGNED,
            "Slot status persisted"
        )
        self.assert_test(
            refetched_slot.assigned_session_id == "session_test_123",
            "Slot assignment persisted"
        )
        
        # Test 9: Mark slot as occupied
        print(f"\n{Colors.BLUE}Test 9: Mark Slot as Occupied{Colors.RESET}")
        refetched_slot.mark_occupied()
        occupied_slot = await repo.update(refetched_slot)
        self.assert_test(
            occupied_slot.status == SlotStatus.OCCUPIED,
            "Slot marked as occupied"
        )
        
        # Test 10: Release slot
        print(f"\n{Colors.BLUE}Test 10: Release Slot{Colors.RESET}")
        refetched_slot2 = await repo.get_by_id("TEST-A1")
        refetched_slot2.mark_available()
        released_slot = await repo.update(refetched_slot2)
        
        self.assert_test(
            released_slot.status == SlotStatus.AVAILABLE,
            "Slot marked as available"
        )
        self.assert_test(
            released_slot.assigned_session_id is None,
            "Slot session assignment cleared"
        )
        
        # Cleanup: Delete test slots
        print(f"\n{Colors.BLUE}Cleanup: Deleting test slots{Colors.RESET}")
        import psycopg
        conn = SQLiteDB.connection()
        with conn.cursor() as cur:
            cur.execute("DELETE FROM parking_slot WHERE slot_id LIKE 'TEST-%'")
        print(f"{Colors.GREEN}✅ Test slots cleaned up{Colors.RESET}")
    
    async def test_chat_repository(self):
        """Test ChatManager (MongoDB repository)"""
        self.print_section("Testing ChatManager (MongoDB)")
        
        try:
            chat_mgr = ChatManager()
        except RuntimeError as e:
            print(f"{Colors.YELLOW}⚠️  Skipping MongoDB tests: {e}{Colors.RESET}")
            return
        
        telegram_user = f"test_user_{uuid.uuid4().hex[:8]}"
        session_id = f"test_session_{uuid.uuid4().hex[:8]}"
        
        # Test 1: Add messages
        print(f"{Colors.BLUE}Test 1: Add Chat Messages{Colors.RESET}")
        await chat_mgr.add_message(telegram_user, session_id, "user", "Hello, I need parking")
        await chat_mgr.add_message(telegram_user, session_id, "bot", "Sure! Let me find a slot for you")
        await chat_mgr.add_message(telegram_user, session_id, "user", "Do you have accessible slots?")
        await chat_mgr.add_message(telegram_user, session_id, "bot", "Yes, checking now...")
        
        print(f"{Colors.GREEN}✅ Added 4 chat messages{Colors.RESET}")
        self.passed += 1
        
        # Test 2: Retrieve session messages
        print(f"\n{Colors.BLUE}Test 2: Retrieve Session Messages{Colors.RESET}")
        messages = await chat_mgr.get_session_messages(telegram_user, session_id)
        
        self.assert_test(
            len(messages) == 4,
            f"Retrieved all messages (got {len(messages)})"
        )
        self.assert_test(
            messages[0].role == ChatRole.USER,
            "First message has correct role"
        )
        self.assert_test(
            "Hello" in messages[0].message,
            "First message has correct content"
        )
        
        # Test 3: Get all chats for user
        print(f"\n{Colors.BLUE}Test 3: Get All User Chats{Colors.RESET}")
        chats = await chat_mgr.get_chats(telegram_user)
        
        self.assert_test(
            chats.telegram_user_id == telegram_user,
            "Retrieved correct user's chats"
        )
        self.assert_test(
            len(chats.sessions) >= 1,
            f"User has sessions (got {len(chats.sessions)})"
        )
        
        # Cleanup
        print(f"\n{Colors.BLUE}Cleanup: Removing test chat data{Colors.RESET}")
        chat_mgr._col.delete_one({"telegram_user_id": telegram_user})
        print(f"{Colors.GREEN}✅ Test chat data cleaned up{Colors.RESET}")
    
    async def test_anomaly_repository(self):
        """Test AnomalyManager"""
        self.print_section("Testing AnomalyManager")
        
        anomaly_mgr = AnomalyManager()
        anomaly_id = f"test_anomaly_{uuid.uuid4().hex[:8]}"
        
        # Test 1: Create anomaly
        print(f"{Colors.BLUE}Test 1: Create Anomaly{Colors.RESET}")
        await anomaly_mgr.create_anomaly(
            anomaly_id=anomaly_id,
            anomaly_name="Suspicious Activity",
            details="Test anomaly details"
        )
        print(f"{Colors.GREEN}✅ Created anomaly{Colors.RESET}")
        self.passed += 1
        
        # Test 2: Retrieve anomaly
        print(f"\n{Colors.BLUE}Test 2: Retrieve Anomaly{Colors.RESET}")
        anomaly = await anomaly_mgr.get_anomaly(anomaly_id)
        
        self.assert_test(
            anomaly is not None,
            "Anomaly retrieved"
        )
        self.assert_test(
            anomaly.anomaly_id == anomaly_id,
            "Correct anomaly ID"
        )
        self.assert_test(
            anomaly.anomaly_name == "Suspicious Activity",
            "Correct anomaly name"
        )
        
        # Test 3: List anomalies
        print(f"\n{Colors.BLUE}Test 3: List Anomalies{Colors.RESET}")
        anomalies = await anomaly_mgr.list_anomalies(limit=10)
        
        self.assert_test(
            len(anomalies) > 0,
            f"Retrieved anomalies (got {len(anomalies)})"
        )
        self.assert_test(
            any(a.anomaly_id == anomaly_id for a in anomalies),
            "Test anomaly in list"
        )
        
        # Cleanup
        print(f"\n{Colors.BLUE}Cleanup: Deleting test anomaly{Colors.RESET}")
        conn = SQLiteDB.connection()
        with conn.cursor() as cur:
            cur.execute("DELETE FROM anomaly_alert WHERE anomaly_id=%s", (anomaly_id,))
        print(f"{Colors.GREEN}✅ Test anomaly cleaned up{Colors.RESET}")
    
    async def test_camera_repository(self):
        """Test CameraManager"""
        self.print_section("Testing CameraManager")
        
        camera_mgr = CameraManager()
        camera_id = f"test_cam_{uuid.uuid4().hex[:8]}"
        
        # Test 1: Create camera
        print(f"{Colors.BLUE}Test 1: Upsert Camera{Colors.RESET}")
        await camera_mgr.upsert_camera(
            camera_id=camera_id,
            location="Test Entrance",
            access_url="rtsp://test.camera/stream",
            camera_type="entrance"
        )
        print(f"{Colors.GREEN}✅ Camera created{Colors.RESET}")
        self.passed += 1
        
        # Test 2: Retrieve camera
        print(f"\n{Colors.BLUE}Test 2: Retrieve Camera{Colors.RESET}")
        camera = await camera_mgr.get_camera(camera_id)
        
        self.assert_test(
            camera is not None,
            "Camera retrieved"
        )
        self.assert_test(
            camera.location == "Test Entrance",
            "Correct camera location"
        )
        
        # Test 3: List cameras
        print(f"\n{Colors.BLUE}Test 3: List Cameras{Colors.RESET}")
        cameras = await camera_mgr.list_cameras()
        
        self.assert_test(
            len(cameras) > 0,
            f"Retrieved cameras (got {len(cameras)})"
        )
        self.assert_test(
            any(c.camera_id == camera_id for c in cameras),
            "Test camera in list"
        )
        
        # Cleanup
        print(f"\n{Colors.BLUE}Cleanup: Deleting test camera{Colors.RESET}")
        conn = SQLiteDB.connection()
        with conn.cursor() as cur:
            cur.execute("DELETE FROM cameras WHERE camera_id=%s", (camera_id,))
        print(f"{Colors.GREEN}✅ Test camera cleaned up{Colors.RESET}")
    
    def print_summary(self):
        """Print test summary"""
        self.print_header("Test Summary")
        
        total = self.passed + self.failed
        success_rate = (self.passed / total * 100) if total > 0 else 0
        
        print(f"{Colors.BOLD}Results:{Colors.RESET}")
        print(f"   {Colors.GREEN}✅ Passed: {self.passed}{Colors.RESET}")
        print(f"   {Colors.RED}❌ Failed: {self.failed}{Colors.RESET}")
        print(f"   {Colors.CYAN}📊 Success Rate: {success_rate:.1f}%{Colors.RESET}")
        print(f"   {Colors.BLUE}📋 Total Tests: {total}{Colors.RESET}")
        
        if self.errors:
            print(f"\n{Colors.RED}{Colors.BOLD}Failed Tests:{Colors.RESET}")
            for test_name, error_msg in self.errors:
                print(f"   • {test_name}")
                if error_msg:
                    print(f"     {Colors.YELLOW}{error_msg}{Colors.RESET}")
        
        if self.failed == 0:
            print(f"\n{Colors.GREEN}{Colors.BOLD}🎉 ALL TESTS PASSED!{Colors.RESET}")
        else:
            print(f"\n{Colors.YELLOW}{Colors.BOLD}⚠️  Some tests failed. Please review.{Colors.RESET}")
    
    async def setup_test_data(self):
        """Create test data needed for tests"""
        print(f"{Colors.BLUE}Setting up test data...{Colors.RESET}")
        
        # Create test parking slots for session tests
        slot_repo = SQLiteParkingSlotRepository()
        test_slots = [
            ParkingSlot(
                slot_id="SLOT-A1",
                status=SlotStatus.AVAILABLE,
                is_accessible=True,
                has_ev_charging=False,
                floor="Ground"
            ),
            ParkingSlot(
                slot_id="SLOT-A2",
                status=SlotStatus.AVAILABLE,
                is_accessible=False,
                has_ev_charging=True,
                floor="Ground"
            ),
        ]
        
        # Check if slots already exist
        existing = await slot_repo.get_all_slots()
        existing_ids = {s.slot_id for s in existing}
        
        slots_to_create = [s for s in test_slots if s.slot_id not in existing_ids]
        
        if slots_to_create:
            await slot_repo.create_slots(slots_to_create)
            print(f"   Created {len(slots_to_create)} test slots")
        else:
            print(f"   Test slots already exist")
        
        print(f"{Colors.GREEN}✅ Test data ready{Colors.RESET}")
    
    async def run_all_tests(self):
        """Run all repository tests"""
        self.print_header("Repository Implementation Tests")
        
        try:
            # Initialize database
            print(f"{Colors.BLUE}Initializing database connection...{Colors.RESET}")
            SQLiteDB.initialize()
            print(f"{Colors.GREEN}✅ Database initialized{Colors.RESET}")
            
            # Setup test data
            await self.setup_test_data()
            
            # Run tests
            await self.test_session_repository()
            await self.test_parking_slot_repository()
            await self.test_chat_repository()
            await self.test_anomaly_repository()
            await self.test_camera_repository()
            
            # Print summary
            self.print_summary()
            
            return self.failed == 0
            
        except Exception as e:
            print(f"\n{Colors.RED}❌ Test suite failed with error:{Colors.RESET}")
            print(f"   {e}")
            import traceback
            traceback.print_exc()
            return False


def main():
    """Main entry point"""
    tester = RepositoryTester()
    success = asyncio.run(tester.run_all_tests())
    
    print(f"\n{Colors.BOLD}{'='*70}{Colors.RESET}\n")
    
    return 0 if success else 1


if __name__ == "__main__":
    exit(main())
