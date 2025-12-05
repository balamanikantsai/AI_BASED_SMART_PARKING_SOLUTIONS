"""
Test Runner for Entrance Manager Tests
Runs all entrance manager tests and provides a summary
"""

import sys
import os
from pathlib import Path
import unittest
from io import StringIO

# Add project root to path
project_root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(project_root))

# ANSI color codes for terminal output
class Colors:
    HEADER = '\033[95m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'


def print_header(text):
    """Print a formatted header"""
    print(f"\n{Colors.BOLD}{Colors.BLUE}{'='*80}{Colors.ENDC}")
    print(f"{Colors.BOLD}{Colors.BLUE}{text.center(80)}{Colors.ENDC}")
    print(f"{Colors.BOLD}{Colors.BLUE}{'='*80}{Colors.ENDC}\n")


def print_section(text):
    """Print a section header"""
    print(f"\n{Colors.CYAN}{Colors.BOLD}{text}{Colors.ENDC}")
    print(f"{Colors.CYAN}{'-'*len(text)}{Colors.ENDC}")


def print_success(text):
    """Print success message"""
    print(f"{Colors.GREEN}✅ {text}{Colors.ENDC}")


def print_error(text):
    """Print error message"""
    print(f"{Colors.RED}❌ {text}{Colors.ENDC}")


def print_warning(text):
    """Print warning message"""
    print(f"{Colors.YELLOW}⚠️  {text}{Colors.ENDC}")


def run_test_file(test_file_path, description):
    """Run tests from a specific test file"""
    print_section(f"Running: {description}")
    
    # Import the test module
    test_dir = Path(__file__).parent
    sys.path.insert(0, str(test_dir))
    
    # Load tests from file
    loader = unittest.TestLoader()
    suite = loader.discover(
        start_dir=str(test_dir),
        pattern=test_file_path,
        top_level_dir=str(test_dir)
    )
    
    # Run tests
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    return result


def main():
    """Main test runner"""
    print_header("ENTRANCE MANAGER TEST SUITE")
    
    print(f"{Colors.BOLD}Testing the entrance manager implementation{Colors.ENDC}")
    print(f"Focus: Verifying the 10-second QR display wait functionality\n")
    
    all_results = []
    
    # Test 1: Unit Tests
    print_section("TEST SET 1: Unit Tests")
    print("Testing individual components and basic functionality...\n")
    result1 = run_test_file("test_entrance_manager.py", "Unit Tests")
    all_results.append(("Unit Tests", result1))
    
    # Test 2: Integration Tests
    print_section("TEST SET 2: Integration Tests")
    print("Testing complete entrance flow with timing verification...\n")
    result2 = run_test_file("test_entrance_integration.py", "Integration Tests")
    all_results.append(("Integration Tests", result2))
    
    # Print Summary
    print_header("TEST SUMMARY")
    
    total_tests = 0
    total_failures = 0
    total_errors = 0
    total_skipped = 0
    
    for name, result in all_results:
        total_tests += result.testsRun
        total_failures += len(result.failures)
        total_errors += len(result.errors)
        total_skipped += len(result.skipped)
        
        print(f"\n{Colors.BOLD}{name}:{Colors.ENDC}")
        print(f"  Tests run: {result.testsRun}")
        
        if len(result.failures) > 0:
            print_error(f"Failures: {len(result.failures)}")
        else:
            print_success(f"Failures: {len(result.failures)}")
            
        if len(result.errors) > 0:
            print_error(f"Errors: {len(result.errors)}")
        else:
            print_success(f"Errors: {len(result.errors)}")
            
        if len(result.skipped) > 0:
            print_warning(f"Skipped: {len(result.skipped)}")
        else:
            print(f"  Skipped: {len(result.skipped)}")
    
    # Overall summary
    print(f"\n{Colors.BOLD}Overall:{Colors.ENDC}")
    print(f"  Total tests: {total_tests}")
    
    if total_failures > 0:
        print_error(f"Total failures: {total_failures}")
    else:
        print_success(f"Total failures: {total_failures}")
        
    if total_errors > 0:
        print_error(f"Total errors: {total_errors}")
    else:
        print_success(f"Total errors: {total_errors}")
        
    if total_skipped > 0:
        print_warning(f"Total skipped: {total_skipped}")
    else:
        print(f"  Total skipped: {total_skipped}")
    
    # Final verdict
    print()
    all_passed = (total_failures == 0 and total_errors == 0)
    
    if all_passed:
        print_success(f"{Colors.BOLD}ALL TESTS PASSED! 🎉{Colors.ENDC}")
        print(f"\n{Colors.GREEN}The entrance manager implementation is correct!{Colors.ENDC}")
        print(f"{Colors.GREEN}✓ 10-second QR display wait is implemented{Colors.ENDC}")
        print(f"{Colors.GREEN}✓ All components working correctly{Colors.ENDC}")
        print(f"{Colors.GREEN}✓ Timing is accurate{Colors.ENDC}")
    else:
        print_error(f"{Colors.BOLD}SOME TESTS FAILED! 💥{Colors.ENDC}")
        print(f"\n{Colors.RED}Please review the failures above and fix the issues.{Colors.ENDC}")
    
    print(f"\n{Colors.BOLD}{'='*80}{Colors.ENDC}\n")
    
    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())
