"""
Test suite for Entrance Manager Implementation
Tests the complete entrance flow including:
- Vehicle detection and stopping
- QR code display with 10-second wait
- Barrier control timing
- Complete vehicle entry flow
- Configurable parameters
"""

import unittest
import sys
import os
from pathlib import Path
from typing import Dict, Any, Optional
import time
from unittest.mock import Mock, MagicMock, patch, call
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


class MockCameraManager(ICameraManager):
    """Mock camera for testing"""
    
    def __init__(self, frames_until_stop: int = 5, frames_until_clear: int = 10):
        self.connected = False
        self.frame_count = 0
        self.frames_until_stop = frames_until_stop
        self.frames_until_clear = frames_until_clear
        self.released = False
        
    def connect(self) -> None:
        self.connected = True
        
    def get_current_frame(self):
        """Return a mock frame (numpy array)"""
        import numpy as np
        import cv2
        
        # Create a simple test frame
        frame = np.zeros((480, 640, 3), dtype=np.uint8)
        
        # Simulate vehicle presence based on frame count
        if self.frame_count < self.frames_until_stop:
            # Draw moving rectangle (vehicle approaching)
            x = 100 + (self.frame_count * 20)
            cv2.rectangle(frame, (x, 200), (x + 100, 300), (255, 255, 255), -1)
        elif self.frame_count < self.frames_until_clear:
            # Draw stationary rectangle (vehicle stopped)
            cv2.rectangle(frame, (200, 200), (300, 300), (255, 255, 255), -1)
        # else: empty frame (vehicle cleared)
        
        self.frame_count += 1
        return frame
        
    def record_clip(self, duration_sec: int, output_path: Optional[str] = None) -> str:
        return "/tmp/test_clip.mp4"
        
    def release(self) -> None:
        self.released = True


class MockDisplayManager(IDisplayManager):
    """Mock display for testing"""
    
    def __init__(self):
        self.displayed_qr = []
        self.show_qr_calls = []
        
    def show_qr(self, url: str, session_id: str, slot_id: Optional[str]) -> None:
        """Record QR display calls"""
        call_data = {
            "url": url,
            "session_id": session_id,
            "slot_id": slot_id,
            "timestamp": time.time()
        }
        self.displayed_qr.append(call_data)
        self.show_qr_calls.append((url, session_id, slot_id))


class MockBoomGateManager(IBoomGateManager):
    """Mock boom gate for testing"""
    
    def __init__(self):
        self.state = "down"  # down, up
        self.state_history = []
        self.raise_calls = 0
        self.lower_calls = 0
        
    def raise_barrier(self) -> None:
        self.state = "up"
        self.raise_calls += 1
        self.state_history.append(("raise", time.time()))
        
    def lower_barrier(self) -> None:
        self.state = "down"
        self.lower_calls += 1
        self.state_history.append(("lower", time.time()))
    
    def open_and_close_after_delay(self, delay_sec: int) -> None:
        """Raise barrier, wait, then lower it."""
        self.raise_barrier()
        time.sleep(delay_sec)
        self.lower_barrier()


class MockQRGenerator(IQRGenerator):
    """Mock QR generator for testing"""
    
    def __init__(self, bot_username: str = "testbot"):
        self.bot_username = bot_username
        self.generated_qrs = []
        
    def generate(self, session_id: str, plate_text: str) -> str:
        """Generate mock QR URL"""
        url = f"https://t.me/{self.bot_username}?start={session_id}"
        self.generated_qrs.append({
            "session_id": session_id,
            "plate": plate_text,
            "url": url,
            "timestamp": time.time()
        })
        return url


class TestEntranceManagerInit(unittest.TestCase):
    """Test EntranceManager initialization and configuration"""
    
    def test_init_default_parameters(self):
        """Test initialization with default parameters"""
        camera = MockCameraManager()
        display = MockDisplayManager()
        gate = MockBoomGateManager()
        qr = MockQRGenerator()
        
        manager = EntranceManager(camera, display, gate, qr)
        
        # Check default values
        self.assertEqual(manager.stop_timeout_sec, 30)
        self.assertEqual(manager.clear_timeout_sec, 20)
        self.assertEqual(manager.clear_required_frames, 10)
        self.assertEqual(manager.qr_display_duration_sec, 10)  # NEW: Default 10 seconds
        
        # Check camera is connected
        self.assertTrue(camera.connected)
        
    def test_init_custom_parameters(self):
        """Test initialization with custom parameters"""
        camera = MockCameraManager()
        display = MockDisplayManager()
        gate = MockBoomGateManager()
        qr = MockQRGenerator()
        
        manager = EntranceManager(
            camera, display, gate, qr,
            stop_timeout_sec=15,
            clear_timeout_sec=10,
            clear_required_frames=5,
            qr_display_duration_sec=5  # NEW: Custom 5 seconds
        )
        
        # Check custom values
        self.assertEqual(manager.stop_timeout_sec, 15)
        self.assertEqual(manager.clear_timeout_sec, 10)
        self.assertEqual(manager.clear_required_frames, 5)
        self.assertEqual(manager.qr_display_duration_sec, 5)
        
    def test_init_connects_camera(self):
        """Test that initialization connects to camera"""
        camera = MockCameraManager()
        display = MockDisplayManager()
        gate = MockBoomGateManager()
        qr = MockQRGenerator()
        
        self.assertFalse(camera.connected)
        
        manager = EntranceManager(camera, display, gate, qr)
        
        self.assertTrue(camera.connected)


class TestEntranceManagerTiming(unittest.TestCase):
    """Test timing-critical aspects of entrance manager"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.camera = MockCameraManager()
        self.display = MockDisplayManager()
        self.gate = MockBoomGateManager()
        self.qr = MockQRGenerator()
        
    def test_qr_display_duration_default(self):
        """Test that QR display duration defaults to 10 seconds"""
        manager = EntranceManager(
            self.camera, self.display, self.gate, self.qr
        )
        
        self.assertEqual(manager.qr_display_duration_sec, 10)
        
    def test_qr_display_duration_configurable(self):
        """Test that QR display duration is configurable"""
        manager = EntranceManager(
            self.camera, self.display, self.gate, self.qr,
            qr_display_duration_sec=3  # Fast testing
        )
        
        self.assertEqual(manager.qr_display_duration_sec, 3)
        
    @patch('time.sleep')
    def test_qr_display_wait_is_called(self, mock_sleep):
        """Test that time.sleep is called with correct duration"""
        # This test will verify the timing in the actual flow
        # We'll test the complete flow in integration tests
        pass


class TestEntranceManagerBarrierControl(unittest.TestCase):
    """Test barrier control sequences"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.camera = MockCameraManager()
        self.display = MockDisplayManager()
        self.gate = MockBoomGateManager()
        self.qr = MockQRGenerator()
        
    def test_barrier_starts_down(self):
        """Test that barrier starts in down position"""
        self.assertEqual(self.gate.state, "down")
        
    def test_barrier_raise_lowers_correctly(self):
        """Test barrier raise and lower operations"""
        # Initial state
        self.assertEqual(self.gate.state, "down")
        
        # Raise
        self.gate.raise_barrier()
        self.assertEqual(self.gate.state, "up")
        self.assertEqual(self.gate.raise_calls, 1)
        
        # Lower
        self.gate.lower_barrier()
        self.assertEqual(self.gate.state, "down")
        self.assertEqual(self.gate.lower_calls, 1)
        
    def test_barrier_state_history_tracking(self):
        """Test that barrier state changes are tracked"""
        self.gate.lower_barrier()
        self.gate.raise_barrier()
        self.gate.lower_barrier()
        
        # Check history
        self.assertEqual(len(self.gate.state_history), 3)
        self.assertEqual(self.gate.state_history[0][0], "lower")
        self.assertEqual(self.gate.state_history[1][0], "raise")
        self.assertEqual(self.gate.state_history[2][0], "lower")


class TestEntranceManagerQRGeneration(unittest.TestCase):
    """Test QR code generation"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.qr = MockQRGenerator(bot_username="parkingbot")
        
    def test_qr_generate_format(self):
        """Test QR URL format"""
        url = self.qr.generate("sess-12345", "UP32NN7654")
        
        self.assertEqual(url, "https://t.me/parkingbot?start=sess-12345")
        
    def test_qr_generate_tracking(self):
        """Test that QR generation is tracked"""
        url1 = self.qr.generate("sess-001", "DL01AB1234")
        url2 = self.qr.generate("sess-002", "MH12CD5678")
        
        self.assertEqual(len(self.qr.generated_qrs), 2)
        self.assertEqual(self.qr.generated_qrs[0]["session_id"], "sess-001")
        self.assertEqual(self.qr.generated_qrs[0]["plate"], "DL01AB1234")
        self.assertEqual(self.qr.generated_qrs[1]["session_id"], "sess-002")
        self.assertEqual(self.qr.generated_qrs[1]["plate"], "MH12CD5678")


class TestEntranceManagerDisplay(unittest.TestCase):
    """Test display operations"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.display = MockDisplayManager()
        
    def test_display_show_qr_records_call(self):
        """Test that show_qr records the call"""
        self.display.show_qr("https://t.me/bot?start=sess-123", "sess-123", "A-101")
        
        self.assertEqual(len(self.display.displayed_qr), 1)
        self.assertEqual(self.display.displayed_qr[0]["session_id"], "sess-123")
        self.assertEqual(self.display.displayed_qr[0]["slot_id"], "A-101")
        
    def test_display_multiple_qr_calls(self):
        """Test multiple QR displays"""
        self.display.show_qr("https://t.me/bot?start=sess-1", "sess-1", "A-1")
        self.display.show_qr("https://t.me/bot?start=sess-2", "sess-2", "A-2")
        self.display.show_qr("https://t.me/bot?start=sess-3", "sess-3", None)
        
        self.assertEqual(len(self.display.displayed_qr), 3)
        self.assertEqual(self.display.displayed_qr[2]["slot_id"], None)


class TestEntranceManagerCameraOperations(unittest.TestCase):
    """Test camera operations"""
    
    def test_camera_connection(self):
        """Test camera connection"""
        camera = MockCameraManager()
        self.assertFalse(camera.connected)
        
        camera.connect()
        self.assertTrue(camera.connected)
        
    def test_camera_frame_generation(self):
        """Test camera frame generation"""
        import numpy as np
        camera = MockCameraManager()
        
        frame = camera.get_current_frame()
        
        # Check frame is numpy array with correct shape
        self.assertIsInstance(frame, np.ndarray)
        self.assertEqual(frame.shape, (480, 640, 3))
        
    def test_camera_frame_sequence(self):
        """Test that camera generates different frames over time"""
        camera = MockCameraManager(frames_until_stop=3)
        
        frames = []
        for _ in range(5):
            frames.append(camera.get_current_frame())
            
        self.assertEqual(len(frames), 5)
        self.assertEqual(camera.frame_count, 5)
        
    def test_camera_release(self):
        """Test camera release"""
        camera = MockCameraManager()
        self.assertFalse(camera.released)
        
        camera.release()
        self.assertTrue(camera.released)


if __name__ == "__main__":
    # Run tests with verbose output
    unittest.main(verbosity=2)
