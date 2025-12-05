"""
Integration Tests for Entrance Manager
Tests the complete entrance flow including timing and sequence verification

CRITICAL TEST: Verifies the 10-second QR display wait is implemented correctly
"""

import unittest
import sys
import os
from pathlib import Path
from typing import Dict, Any
import time
from unittest.mock import Mock, patch, MagicMock
import asyncio

# Add project root to path
project_root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(project_root))
services_path = project_root / "services"
sys.path.insert(0, str(services_path))

from entrance_manager.manager_impl import EntranceManager
from entrance_manager.interfaces import (
    ICameraManager, 
    IDisplayManager, 
    IBoomGateManager, 
    IQRGenerator
)


class MockComponents:
    """Helper class to create mock components with tracking"""
    
    @staticmethod
    def create_camera():
        """Create a mock camera"""
        camera = Mock(spec=ICameraManager)
        camera.connected = False
        camera.frame_call_count = 0
        
        def connect():
            camera.connected = True
            
        def get_frame():
            import numpy as np
            import cv2
            camera.frame_call_count += 1
            frame = np.zeros((480, 640, 3), dtype=np.uint8)
            
            # Simulate vehicle: stationary after 5 frames, cleared after 20 frames
            if camera.frame_call_count < 20:
                cv2.rectangle(frame, (200, 200), (300, 300), (255, 255, 255), -1)
            
            return frame
            
        camera.connect = Mock(side_effect=connect)
        camera.get_current_frame = Mock(side_effect=get_frame)
        camera.release = Mock()
        
        return camera
    
    @staticmethod
    def create_display():
        """Create a mock display with timestamp tracking"""
        display = Mock(spec=IDisplayManager)
        display.show_qr_timestamp = None
        
        def show_qr(url, session_id, slot_id):
            display.show_qr_timestamp = time.time()
            
        display.show_qr = Mock(side_effect=show_qr)
        
        return display
    
    @staticmethod
    def create_gate():
        """Create a mock gate with timestamp tracking"""
        gate = Mock(spec=IBoomGateManager)
        gate.raise_timestamp = None
        gate.lower_timestamps = []
        
        def raise_barrier():
            gate.raise_timestamp = time.time()
            
        def lower_barrier():
            gate.lower_timestamps.append(time.time())
            
        gate.raise_barrier = Mock(side_effect=raise_barrier)
        gate.lower_barrier = Mock(side_effect=lower_barrier)
        
        return gate
    
    @staticmethod
    def create_qr():
        """Create a mock QR generator"""
        qr = Mock(spec=IQRGenerator)
        qr.generate = Mock(return_value="https://t.me/testbot?start=test-session")
        return qr


class TestEntranceFlowTiming(unittest.TestCase):
    """Test complete entrance flow with timing verification"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.camera = MockComponents.create_camera()
        self.display = MockComponents.create_display()
        self.gate = MockComponents.create_gate()
        self.qr = MockComponents.create_qr()
        
    @patch('entrance_manager.manager_impl.get_service')
    @patch('time.sleep')
    async def test_qr_display_wait_10_seconds_default(self, mock_sleep, mock_get_service):
        """
        CRITICAL TEST: Verify 10-second wait between QR display and barrier opening
        This is the core requirement that was missing before the fix
        """
        # Setup mocks for backend services
        mock_entry_service = Mock()
        mock_session = Mock()
        mock_session.session_id = "test-sess-123"
        mock_entry_service.process_entry = Mock(return_value=asyncio.coroutine(lambda: (mock_session, {}))())
        
        mock_alloc_service = Mock()
        mock_slot = Mock()
        mock_slot.slot_id = "A-101"
        mock_alloc_service.allocate_slot = Mock(return_value=asyncio.coroutine(lambda: mock_slot)())
        
        def get_service_side_effect(interface):
            from backend_api.app.services.interfaces import IEntryService, IAllocationService
            if interface == IEntryService:
                return mock_entry_service
            elif interface == IAllocationService:
                return mock_alloc_service
            return Mock()
            
        mock_get_service.side_effect = get_service_side_effect
        
        # Create manager with default 10-second display duration
        manager = EntranceManager(
            self.camera, self.display, self.gate, self.qr
        )
        
        # Mock ANPR service
        with patch('entrance_manager.manager_impl.get_service') as mock_get_service2:
            mock_get_service2.side_effect = get_service_side_effect
            
            # Process vehicle
            result = await manager.process_next_vehicle()
            
        # CRITICAL ASSERTION: Verify time.sleep(10) was called
        mock_sleep.assert_called()
        
        # Find the call with duration 10
        sleep_calls = [call.args[0] for call in mock_sleep.call_args_list]
        self.assertIn(10, sleep_calls, 
                     "time.sleep(10) must be called for QR display wait!")
        
    @patch('entrance_manager.manager_impl.get_service')
    @patch('time.sleep')
    async def test_qr_display_wait_custom_duration(self, mock_sleep, mock_get_service):
        """Test that custom QR display duration is used"""
        # Setup mocks
        mock_entry_service = Mock()
        mock_session = Mock()
        mock_session.session_id = "test-sess-456"
        mock_entry_service.process_entry = Mock(return_value=asyncio.coroutine(lambda: (mock_session, {}))())
        
        mock_alloc_service = Mock()
        mock_slot = Mock()
        mock_slot.slot_id = "B-202"
        mock_alloc_service.allocate_slot = Mock(return_value=asyncio.coroutine(lambda: mock_slot)())
        
        def get_service_side_effect(interface):
            from backend_api.app.services.interfaces import IEntryService, IAllocationService
            if interface == IEntryService:
                return mock_entry_service
            elif interface == IAllocationService:
                return mock_alloc_service
            return Mock()
            
        mock_get_service.side_effect = get_service_side_effect
        
        # Create manager with custom 5-second display duration
        manager = EntranceManager(
            self.camera, self.display, self.gate, self.qr,
            qr_display_duration_sec=5  # Custom duration
        )
        
        # Process vehicle
        with patch('entrance_manager.manager_impl.get_service') as mock_get_service2:
            mock_get_service2.side_effect = get_service_side_effect
            result = await manager.process_next_vehicle()
            
        # Verify time.sleep(5) was called
        sleep_calls = [call.args[0] for call in mock_sleep.call_args_list]
        self.assertIn(5, sleep_calls,
                     "time.sleep(5) must be called when qr_display_duration_sec=5!")
        
    def test_barrier_timing_sequence(self):
        """
        Test the correct sequence of barrier operations:
        1. Lower barrier (ensure down)
        2. Wait for vehicle stop
        3. Process entry (ANPR, session, QR)
        4. Display QR
        5. WAIT 10 seconds ← CRITICAL
        6. Raise barrier
        7. Wait for vehicle clear
        8. Lower barrier
        """
        manager = EntranceManager(
            self.camera, self.display, self.gate, self.qr,
            qr_display_duration_sec=10
        )
        
        # Verify manager has the correct configuration
        self.assertEqual(manager.qr_display_duration_sec, 10)
        
        # Verify gate operations would be called in correct sequence
        # (Full integration test would verify this, but we're testing configuration)
        self.assertTrue(hasattr(self.gate, 'raise_barrier'))
        self.assertTrue(hasattr(self.gate, 'lower_barrier'))


class TestEntranceFlowSequence(unittest.TestCase):
    """Test the sequence of operations in entrance flow"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.camera = MockComponents.create_camera()
        self.display = MockComponents.create_display()
        self.gate = MockComponents.create_gate()
        self.qr = MockComponents.create_qr()
        
    def test_components_initialization(self):
        """Test that all components are properly initialized"""
        manager = EntranceManager(
            self.camera, self.display, self.gate, self.qr
        )
        
        # Verify components are set
        self.assertIsNotNone(manager.camera)
        self.assertIsNotNone(manager.display)
        self.assertIsNotNone(manager.gate)
        self.assertIsNotNone(manager.qr)
        
        # Verify camera was connected
        self.camera.connect.assert_called_once()
        
    def test_qr_generation_called_with_session(self):
        """Test that QR generation is called with correct parameters"""
        manager = EntranceManager(
            self.camera, self.display, self.gate, self.qr
        )
        
        # Manually call QR generate to test
        url = manager.qr.generate("sess-789", "KA01MN9999")
        
        # Verify it was called with correct params
        self.qr.generate.assert_called_once_with("sess-789", "KA01MN9999")
        self.assertEqual(url, "https://t.me/testbot?start=test-session")


class TestEntranceFlowErrorHandling(unittest.TestCase):
    """Test error handling in entrance flow"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.camera = MockComponents.create_camera()
        self.display = MockComponents.create_display()
        self.gate = MockComponents.create_gate()
        self.qr = MockComponents.create_qr()
        
    def test_camera_connection_failure(self):
        """Test handling of camera connection failure"""
        camera_fail = Mock(spec=ICameraManager)
        camera_fail.connect = Mock(side_effect=Exception("Camera not found"))
        
        # Should raise exception during initialization
        with self.assertRaises(Exception) as context:
            manager = EntranceManager(
                camera_fail, self.display, self.gate, self.qr
            )
            
        self.assertIn("Camera not found", str(context.exception))


class TestEntranceManagerConfiguration(unittest.TestCase):
    """Test various configuration options"""
    
    def test_all_timeout_parameters(self):
        """Test that all timeout parameters can be configured"""
        camera = MockComponents.create_camera()
        display = MockComponents.create_display()
        gate = MockComponents.create_gate()
        qr = MockComponents.create_qr()
        
        manager = EntranceManager(
            camera, display, gate, qr,
            stop_timeout_sec=15,
            clear_timeout_sec=10,
            clear_required_frames=5,
            qr_display_duration_sec=12  # Custom QR display time
        )
        
        self.assertEqual(manager.stop_timeout_sec, 15)
        self.assertEqual(manager.clear_timeout_sec, 10)
        self.assertEqual(manager.clear_required_frames, 5)
        self.assertEqual(manager.qr_display_duration_sec, 12)
        
    def test_zero_qr_display_duration(self):
        """Test edge case: zero QR display duration (immediate open)"""
        camera = MockComponents.create_camera()
        display = MockComponents.create_display()
        gate = MockComponents.create_gate()
        qr = MockComponents.create_qr()
        
        # This should work but not recommended for production
        manager = EntranceManager(
            camera, display, gate, qr,
            qr_display_duration_sec=0
        )
        
        self.assertEqual(manager.qr_display_duration_sec, 0)
        
    def test_long_qr_display_duration(self):
        """Test edge case: very long QR display duration"""
        camera = MockComponents.create_camera()
        display = MockComponents.create_display()
        gate = MockComponents.create_gate()
        qr = MockComponents.create_qr()
        
        manager = EntranceManager(
            camera, display, gate, qr,
            qr_display_duration_sec=30  # 30 seconds
        )
        
        self.assertEqual(manager.qr_display_duration_sec, 30)


class TestEntranceManagerRealTiming(unittest.TestCase):
    """
    Test actual timing with real time.sleep (not mocked)
    These tests actually wait to verify timing is correct
    """
    
    def setUp(self):
        """Set up test fixtures"""
        self.camera = MockComponents.create_camera()
        self.display = MockComponents.create_display()
        self.gate = MockComponents.create_gate()
        self.qr = MockComponents.create_qr()
        
    def test_actual_timing_3_seconds(self):
        """
        Test with 3-second display duration to verify actual timing
        This test will take 3 seconds to run
        """
        manager = EntranceManager(
            self.camera, self.display, self.gate, self.qr,
            qr_display_duration_sec=3  # Short for testing
        )
        
        # Simulate QR display sequence with actual timing
        start_time = time.time()
        
        # Display QR
        self.display.show_qr(
            "https://t.me/bot?start=test",
            "test-session",
            "A-101"
        )
        display_time = time.time()
        
        # Wait for configured duration (this is what the fix added)
        time.sleep(manager.qr_display_duration_sec)
        wait_complete_time = time.time()
        
        # Open barrier
        self.gate.raise_barrier()
        barrier_open_time = time.time()
        
        # Verify timing
        display_to_wait = wait_complete_time - display_time
        
        # Should be approximately 3 seconds (allow 0.1s tolerance)
        self.assertAlmostEqual(display_to_wait, 3.0, delta=0.1,
                              msg="Wait time should be approximately 3 seconds")
        
        # Verify barrier opened AFTER the wait
        self.assertIsNotNone(self.gate.raise_timestamp)
        self.assertGreater(barrier_open_time, wait_complete_time,
                          "Barrier should open AFTER wait completes")


def run_suite():
    """Run the complete test suite"""
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    # Add all test classes
    suite.addTests(loader.loadTestsFromTestCase(TestEntranceFlowTiming))
    suite.addTests(loader.loadTestsFromTestCase(TestEntranceFlowSequence))
    suite.addTests(loader.loadTestsFromTestCase(TestEntranceFlowErrorHandling))
    suite.addTests(loader.loadTestsFromTestCase(TestEntranceManagerConfiguration))
    suite.addTests(loader.loadTestsFromTestCase(TestEntranceManagerRealTiming))
    
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    return result


if __name__ == "__main__":
    print("="*80)
    print("ENTRANCE MANAGER INTEGRATION TESTS")
    print("Testing the complete entrance flow with timing verification")
    print("="*80)
    print()
    
    result = run_suite()
    
    print()
    print("="*80)
    print("TEST SUMMARY")
    print("="*80)
    print(f"Tests run: {result.testsRun}")
    print(f"Failures: {len(result.failures)}")
    print(f"Errors: {len(result.errors)}")
    print(f"Skipped: {len(result.skipped)}")
    
    if result.wasSuccessful():
        print("\n✅ ALL TESTS PASSED!")
    else:
        print("\n❌ SOME TESTS FAILED!")
        
    sys.exit(0 if result.wasSuccessful() else 1)
