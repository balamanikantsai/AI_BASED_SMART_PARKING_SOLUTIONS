"""
Pytest configuration for exit service tests.

This file is automatically loaded by pytest before running tests.
It sets up the Python path and mocks for testing exit manager.
"""

import sys
import os
from unittest.mock import Mock, MagicMock

# Get absolute paths
CONFTEST_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(CONFTEST_DIR, '..', '..'))
SERVICES_PATH = os.path.join(PROJECT_ROOT, 'services')

# Configure Python path at the very beginning
paths_to_add = [SERVICES_PATH, PROJECT_ROOT]
for path in paths_to_add:
    while path in sys.path:
        sys.path.remove(path)
    sys.path.insert(0, path)

# Mock backend_api modules to avoid heavy dependencies during testing
# This allows us to test exit_manager without loading the entire backend
print(f"\n{'='*70}")
print(f"Exit Service Test Environment")
print(f"{'='*70}")
print(f"Setting up mocks for backend_api dependencies...")

# Create mock modules for backend_api
sys.modules['backend_api'] = MagicMock()
sys.modules['backend_api.app'] = MagicMock()
sys.modules['backend_api.app.container'] = MagicMock()
sys.modules['backend_api.app.repositories'] = MagicMock()
sys.modules['backend_api.app.repositories.interfaces'] = MagicMock()
sys.modules['backend_api.app.domain'] = MagicMock()
sys.modules['backend_api.app.domain.models'] = MagicMock()

# Create mock get_service function
def mock_get_service(service_class):
    """Mock get_service function that returns a mock service"""
    return Mock(spec=service_class)

sys.modules['backend_api.app.container'].get_service = mock_get_service

# Create mock classes for domain models
class MockPlateNumber:
    def __init__(self, text):
        self.text = text

class MockSessionStatus:
    ACTIVE = "ACTIVE"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"

class MockParkingSession:
    def __init__(self):
        self.session_id = "mock-session"
        self.plate_number = "MOCK123"
        self.is_paid = False
        self.status = MockSessionStatus.ACTIVE

sys.modules['backend_api.app.domain.models'].PlateNumber = MockPlateNumber
sys.modules['backend_api.app.domain.models'].SessionStatus = MockSessionStatus
sys.modules['backend_api.app.domain.models'].ParkingSession = MockParkingSession

# Mock cv_services modules
sys.modules['cv_services'] = MagicMock()
sys.modules['cv_services.anpr'] = MagicMock()
sys.modules['cv_services.anpr.interfaces'] = MagicMock()

# Create a proper mock module for service_stub
mock_service_stub = Mock()

# Mock recognize_plate function as a regular (non-async) function
def mock_recognize_plate(image_bytes):
    """Mock ANPR function that returns a test plate number (synchronous)"""
    return "TEST123"

# Assign the mock function to the mock module
mock_service_stub.recognize_plate = mock_recognize_plate
sys.modules['cv_services.anpr.service_stub'] = mock_service_stub

print(f"✅ Mock modules configured")
print(f"Project root: {PROJECT_ROOT}")
print(f"Services path: {SERVICES_PATH}")
print(f"{'='*70}\n")
