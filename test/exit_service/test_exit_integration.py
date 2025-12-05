"""
Integration tests for Exit Manager.

These tests verify the complete flow of the exit manager system
with more realistic scenarios and timing.
"""

import pytest
import asyncio
import time
from unittest.mock import Mock, AsyncMock, patch
import numpy as np

import sys
import os

# Add services to path
SERVICES_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), '../..', 'services'))
if SERVICES_PATH not in sys.path:
    sys.path.insert(0, SERVICES_PATH)

# Add backend_api to path
BACKEND_API_PATH = os.path.join(SERVICES_PATH, 'backend_api')
if BACKEND_API_PATH not in sys.path:
    sys.path.insert(0, BACKEND_API_PATH)

from exit_manager.manager_impl import ExitManager
from exit_manager.managers import DisplayManager, BoomGateManager, QRChecker
from exit_manager.interfaces import ICameraManager
from backend_api.app.domain.models import ParkingSession, SessionStatus


# ============================================================================
# Fixtures
# ============================================================================

@pytest.fixture
def mock_camera_with_vehicle():
    """Mock camera that simulates a vehicle stopping and then leaving."""
    camera = Mock(spec=ICameraManager)
    camera.connect = Mock()
    camera.release = Mock()
    camera.record_clip = Mock(return_value="/tmp/test_clip.avi")
    
    # Create frames that simulate vehicle movement
    frame_count = [0]
    
    def get_frame():
        # Simple simulation: return same frame each time
        frame = np.zeros((480, 640, 3), dtype=np.uint8)
        frame_count[0] += 1
        return frame
    
    camera.get_current_frame = Mock(side_effect=get_frame)
    return camera


@pytest.fixture
def real_display():
    """Real display manager (outputs to console)."""
    return DisplayManager()


@pytest.fixture
def real_gate():
    """Real boom gate manager (outputs to console)."""
    return BoomGateManager()


@pytest.fixture
def real_qr_checker():
    """Real QR checker."""
    return QRChecker(bot_username="testbot")


# ============================================================================
# Integration Test: Full Exit Flow - Paid Session
# ============================================================================

@pytest.mark.asyncio
async def test_full_exit_flow_paid_session(mock_camera_with_vehicle, real_display, real_gate, real_qr_checker, capsys):
    """
    Integration test: Complete exit flow for a vehicle with paid session.
    
    Scenario:
    1. Vehicle arrives and stops
    2. ANPR recognizes plate
    3. System finds paid session
    4. Barrier opens
    5. Vehicle leaves
    6. Barrier closes
    """
    manager = ExitManager(
        camera=mock_camera_with_vehicle,
        display=real_display,
        gate=real_gate,
        qr=real_qr_checker,
        stop_timeout_sec=2,
        clear_timeout_sec=2,
        payment_timeout_sec=5
    )
    
    # Create a paid session
    paid_session = Mock(spec=ParkingSession)
    paid_session.session_id = "integration-test-123"
    paid_session.plate_number = "TEST001"
    paid_session.is_paid = True
    paid_session.status = SessionStatus.ACTIVE
    
    # Mock the vehicle detection to succeed quickly
    with patch.object(manager, '_wait_for_vehicle_stop', return_value=True):
        with patch.object(manager, '_wait_for_vehicle_clear', return_value=True):
            # Mock backend services
            with patch('exit_manager.manager_impl.get_service') as mock_get_service:
                mock_repo = AsyncMock()
                mock_repo.get_today_session_by_plate = AsyncMock(return_value=paid_session)
                mock_get_service.return_value = mock_repo
                
                with patch('cv_services.anpr.service_stub.recognize_plate', return_value="TEST001"):
                    result = await manager.process_next_vehicle()
    
    # Verify results
    assert result["ok"] is True
    assert result["paid"] is True
    assert result["session_id"] == "integration-test-123"
    assert result["plate"] == "TEST001"
    
    # Check console output
    captured = capsys.readouterr()
    assert "[EXIT DISPLAY] Payment verified. Please proceed." in captured.out
    assert "[Exit BoomGate] Barrier UP" in captured.out
    assert "[Exit BoomGate] Barrier DOWN" in captured.out


# ============================================================================
# Integration Test: Full Exit Flow - Unpaid Session (Payment Completed)
# ============================================================================

@pytest.mark.asyncio
async def test_full_exit_flow_payment_completed(mock_camera_with_vehicle, real_display, real_gate, real_qr_checker, capsys):
    """
    Integration test: Complete exit flow where payment is completed during polling.
    
    Scenario:
    1. Vehicle arrives and stops
    2. ANPR recognizes plate
    3. System finds unpaid session
    4. QR code displayed
    5. Payment completed during wait
    6. Barrier opens
    7. Vehicle leaves
    8. Barrier closes
    """
    manager = ExitManager(
        camera=mock_camera_with_vehicle,
        display=real_display,
        gate=real_gate,
        qr=real_qr_checker,
        stop_timeout_sec=2,
        clear_timeout_sec=2,
        payment_timeout_sec=5,
        payment_poll_interval_sec=0.5
    )
    
    # Create unpaid and paid sessions
    unpaid_session = Mock(spec=ParkingSession)
    unpaid_session.session_id = "payment-test-456"
    unpaid_session.plate_number = "TEST002"
    unpaid_session.is_paid = False
    
    paid_session = Mock(spec=ParkingSession)
    paid_session.session_id = "payment-test-456"
    paid_session.plate_number = "TEST002"
    paid_session.is_paid = True
    
    with patch.object(manager, '_wait_for_vehicle_stop', return_value=True):
        with patch.object(manager, '_wait_for_vehicle_clear', return_value=True):
            with patch('exit_manager.manager_impl.get_service') as mock_get_service:
                mock_repo = AsyncMock()
                mock_repo.get_today_session_by_plate = AsyncMock(return_value=unpaid_session)
                # Simulate payment completed on second poll
                mock_repo.get_by_id = AsyncMock(side_effect=[unpaid_session, paid_session])
                mock_get_service.return_value = mock_repo
                
                with patch('cv_services.anpr.service_stub.recognize_plate', return_value="TEST002"):
                    result = await manager.process_next_vehicle()
    
    assert result["ok"] is True
    assert result["paid"] is True
    assert result["session_id"] == "payment-test-456"
    
    captured = capsys.readouterr()
    assert "[EXIT DISPLAY] Please scan to pay via Telegram" in captured.out
    assert "[EXIT DISPLAY] Payment QR (base64 PNG):" in captured.out
    assert "[EXIT DISPLAY] Payment received. Thank you!" in captured.out
    assert "[Exit BoomGate] Barrier UP" in captured.out


# ============================================================================
# Integration Test: Full Exit Flow - Payment Timeout
# ============================================================================

@pytest.mark.asyncio
async def test_full_exit_flow_payment_timeout(mock_camera_with_vehicle, real_display, real_gate, real_qr_checker, capsys):
    """
    Integration test: Exit flow where payment times out.
    
    Scenario:
    1. Vehicle arrives and stops
    2. ANPR recognizes plate
    3. System finds unpaid session
    4. QR code displayed
    5. Payment NOT completed within timeout
    6. Error message shown
    7. Barrier remains closed
    """
    manager = ExitManager(
        camera=mock_camera_with_vehicle,
        display=real_display,
        gate=real_gate,
        qr=real_qr_checker,
        stop_timeout_sec=2,
        clear_timeout_sec=2,
        payment_timeout_sec=2,  # Short timeout for test
        payment_poll_interval_sec=0.5
    )
    
    unpaid_session = Mock(spec=ParkingSession)
    unpaid_session.session_id = "timeout-test-789"
    unpaid_session.plate_number = "TEST003"
    unpaid_session.is_paid = False
    
    with patch.object(manager, '_wait_for_vehicle_stop', return_value=True):
        with patch('exit_manager.manager_impl.get_service') as mock_get_service:
            mock_repo = AsyncMock()
            mock_repo.get_today_session_by_plate = AsyncMock(return_value=unpaid_session)
            # Always return unpaid session (payment never completes)
            mock_repo.get_by_id = AsyncMock(return_value=unpaid_session)
            mock_get_service.return_value = mock_repo
            
            with patch('cv_services.anpr.service_stub.recognize_plate', return_value="TEST003"):
                start_time = time.time()
                result = await manager.process_next_vehicle()
                elapsed = time.time() - start_time
    
    assert result["ok"] is False
    assert result["message"] == "Payment not completed"
    assert result["plate"] == "TEST003"
    
    # Verify timeout was respected (should be around 2 seconds)
    assert elapsed >= 2.0
    assert elapsed < 5.0
    
    captured = capsys.readouterr()
    assert "[EXIT DISPLAY] Please scan to pay via Telegram" in captured.out
    assert "[EXIT DISPLAY] Payment not completed. Please contact support." in captured.out


# ============================================================================
# Integration Test: No Session Found
# ============================================================================

@pytest.mark.asyncio
async def test_full_exit_flow_no_session(mock_camera_with_vehicle, real_display, real_gate, real_qr_checker, capsys):
    """
    Integration test: Vehicle with no active session.
    
    Scenario:
    1. Vehicle arrives and stops
    2. ANPR recognizes plate
    3. No session found in system
    4. Error message shown
    5. Barrier remains closed
    """
    manager = ExitManager(
        camera=mock_camera_with_vehicle,
        display=real_display,
        gate=real_gate,
        qr=real_qr_checker,
        stop_timeout_sec=2
    )
    
    with patch.object(manager, '_wait_for_vehicle_stop', return_value=True):
        with patch('exit_manager.manager_impl.get_service') as mock_get_service:
            mock_repo = AsyncMock()
            mock_repo.get_today_session_by_plate = AsyncMock(return_value=None)
            mock_get_service.return_value = mock_repo
            
            with patch('cv_services.anpr.service_stub.recognize_plate', return_value="UNKNOWN999"):
                result = await manager.process_next_vehicle()
    
    assert result["ok"] is False
    assert result["message"] == "No session for plate today"
    
    captured = capsys.readouterr()
    assert "[EXIT DISPLAY] No active session found for UNKNOWN999" in captured.out


# ============================================================================
# Integration Test: No Vehicle Detected
# ============================================================================

@pytest.mark.asyncio
async def test_full_exit_flow_no_vehicle(mock_camera_with_vehicle, real_display, real_gate, real_qr_checker, capsys):
    """
    Integration test: No vehicle detected within timeout.
    
    Scenario:
    1. Wait for vehicle
    2. Timeout (no vehicle)
    3. Return error
    """
    manager = ExitManager(
        camera=mock_camera_with_vehicle,
        display=real_display,
        gate=real_gate,
        qr=real_qr_checker,
        stop_timeout_sec=1  # Short timeout
    )
    
    # Mock vehicle detection to fail
    with patch.object(manager, '_wait_for_vehicle_stop', return_value=False):
        result = await manager.process_next_vehicle()
    
    assert result["ok"] is False
    assert result["message"] == "No vehicle detected"
    
    captured = capsys.readouterr()
    assert "[Exit BoomGate] Barrier DOWN" in captured.out


# ============================================================================
# Integration Test: Barrier Operations Timing
# ============================================================================

@pytest.mark.asyncio
async def test_barrier_timing(mock_camera_with_vehicle, real_display, real_gate, real_qr_checker, capsys):
    """
    Integration test: Verify barrier operations happen in correct sequence.
    
    Verifies:
    1. Barrier lowered at start
    2. Barrier raised after payment verified
    3. Barrier lowered after vehicle clears
    """
    manager = ExitManager(
        camera=mock_camera_with_vehicle,
        display=real_display,
        gate=real_gate,
        qr=real_qr_checker
    )
    
    paid_session = Mock(spec=ParkingSession)
    paid_session.session_id = "barrier-test"
    paid_session.is_paid = True
    
    with patch.object(manager, '_wait_for_vehicle_stop', return_value=True):
        with patch.object(manager, '_wait_for_vehicle_clear', return_value=True):
            with patch('exit_manager.manager_impl.get_service') as mock_get_service:
                mock_repo = AsyncMock()
                mock_repo.get_today_session_by_plate = AsyncMock(return_value=paid_session)
                mock_get_service.return_value = mock_repo
                
                with patch('cv_services.anpr.service_stub.recognize_plate', return_value="BARRIER01"):
                    result = await manager.process_next_vehicle()
    
    captured = capsys.readouterr()
    output_lines = captured.out.strip().split('\n')
    
    # Find barrier operations in order
    barrier_events = [line for line in output_lines if 'Barrier' in line]
    
    # Should have at least: DOWN (start), UP (open), DOWN (close)
    assert len(barrier_events) >= 2
    assert "DOWN" in barrier_events[0]  # Initial lower
    assert "UP" in barrier_events[-2]   # Raised for vehicle
    assert "DOWN" in barrier_events[-1]  # Lowered after clear


# ============================================================================
# Integration Test: Multiple Vehicles Sequentially
# ============================================================================

@pytest.mark.asyncio
async def test_multiple_vehicles_sequential(mock_camera_with_vehicle, real_display, real_gate, real_qr_checker):
    """
    Integration test: Process multiple vehicles in sequence.
    
    Verifies system can handle multiple vehicles one after another.
    """
    manager = ExitManager(
        camera=mock_camera_with_vehicle,
        display=real_display,
        gate=real_gate,
        qr=real_qr_checker,
        stop_timeout_sec=1,
        clear_timeout_sec=1
    )
    
    # Create sessions for 3 vehicles
    sessions = []
    for i in range(3):
        session = Mock(spec=ParkingSession)
        session.session_id = f"multi-test-{i}"
        session.plate_number = f"MULTI{i:03d}"
        session.is_paid = True
        sessions.append(session)
    
    results = []
    
    with patch.object(manager, '_wait_for_vehicle_stop', return_value=True):
        with patch.object(manager, '_wait_for_vehicle_clear', return_value=True):
            with patch('exit_manager.manager_impl.get_service') as mock_get_service:
                mock_repo = AsyncMock()
                
                # Process each vehicle
                for i, session in enumerate(sessions):
                    mock_repo.get_today_session_by_plate = AsyncMock(return_value=session)
                    mock_get_service.return_value = mock_repo
                    
                    with patch('cv_services.anpr.service_stub.recognize_plate', return_value=session.plate_number):
                        result = await manager.process_next_vehicle()
                        results.append(result)
    
    # All vehicles should be processed successfully
    assert len(results) == 3
    for i, result in enumerate(results):
        assert result["ok"] is True
        assert result["paid"] is True
        assert result["session_id"] == f"multi-test-{i}"
        assert result["plate"] == f"MULTI{i:03d}"


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
