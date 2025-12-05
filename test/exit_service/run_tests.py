"""
Test runner for Exit Service tests.

Run this script to execute all exit service tests with proper configuration.

Usage:
    python run_tests.py              # Run all tests
    python run_tests.py -v           # Verbose mode
    python run_tests.py -k test_name # Run specific test
    python run_tests.py --cov        # With coverage report
"""

import sys
import os
import pytest

# Add project root to path
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '../..'))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

# Add services to path
SERVICES_PATH = os.path.join(PROJECT_ROOT, 'services')
if SERVICES_PATH not in sys.path:
    sys.path.insert(0, SERVICES_PATH)

# Add backend_api to path (needed for imports in exit_manager)
BACKEND_API_PATH = os.path.join(SERVICES_PATH, 'backend_api')
if BACKEND_API_PATH not in sys.path:
    sys.path.insert(0, BACKEND_API_PATH)


def main():
    """Run the test suite."""
    # Get the directory containing this script
    test_dir = os.path.dirname(os.path.abspath(__file__))
    
    # Default pytest arguments
    args = [
        test_dir,
        "-v",  # Verbose
        "--tb=short",  # Short traceback format
        "--color=yes",  # Colored output
        "-ra",  # Show summary of all test outcomes
    ]
    
    # Add any command line arguments passed to this script
    if len(sys.argv) > 1:
        # Remove the first argument (script name) and add the rest
        args.extend(sys.argv[1:])
    
    print("=" * 70)
    print("Exit Service Test Suite")
    print("=" * 70)
    print(f"Test directory: {test_dir}")
    print(f"Project root: {PROJECT_ROOT}")
    print(f"Services path: {SERVICES_PATH}")
    print("=" * 70)
    print()
    
    # Run pytest
    exit_code = pytest.main(args)
    
    print()
    print("=" * 70)
    if exit_code == 0:
        print("✅ All tests passed!")
    else:
        print(f"❌ Tests failed with exit code: {exit_code}")
    print("=" * 70)
    
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
