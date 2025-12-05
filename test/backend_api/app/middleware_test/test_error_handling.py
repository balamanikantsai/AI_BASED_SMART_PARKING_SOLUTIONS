"""
Test suite for middleware error handling and logging

Tests:
- ErrorHandler: Error handling, logging, HTTPException handling
- RequestLogger: Request logging, response logging
"""

import sys
from pathlib import Path
PROJECT_ROOT = Path(__file__).parent.parent.parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "services"))

import asyncio
import logging
import tempfile
from datetime import datetime
from io import StringIO

from fastapi import Request, HTTPException
from fastapi.responses import JSONResponse

from backend_api.app.middleware.error_handling import ErrorHandler, RequestLogger


class Colors:
    """ANSI color codes for terminal output"""
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    MAGENTA = '\033[95m'
    RESET = '\033[0m'
    BOLD = '\033[1m'


class MockRequest:
    """Mock FastAPI Request object for testing"""
    
    def __init__(self, method: str = "GET", path: str = "/test", client_host: str = "127.0.0.1"):
        self.method = method
        self.url = MockURL(path)
        self.client = MockClient(client_host)


class MockURL:
    """Mock URL object"""
    
    def __init__(self, path: str):
        self.path = path
    
    def __str__(self):
        return f"http://localhost:8000{self.path}"


class MockClient:
    """Mock Client object"""
    
    def __init__(self, host: str):
        self.host = host


class MiddlewareTester:
    """Test middleware error handling and logging"""
    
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
    
    async def test_error_handler(self):
        """Test ErrorHandler class"""
        self.print_section("Testing ErrorHandler")
        
        # Test 1: ErrorHandler initialization
        print(f"{Colors.BLUE}Test 1: ErrorHandler Initialization{Colors.RESET}")
        handler = ErrorHandler()
        
        self.assert_test(
            handler is not None,
            "ErrorHandler instance created"
        )
        self.assert_test(
            handler.logger is not None,
            "Logger initialized"
        )
        self.assert_test(
            handler.logger.name == "backend_api.app.middleware.error_handling",
            "Logger has correct name"
        )
        
        # Test 2: Handle HTTPException
        print(f"\n{Colors.BLUE}Test 2: Handle HTTPException{Colors.RESET}")
        request = MockRequest(method="GET", path="/test/404")
        http_exc = HTTPException(status_code=404, detail="Resource not found")
        
        response = await handler.handle_error(request, http_exc)
        
        self.assert_test(
            isinstance(response, JSONResponse),
            "Returns JSONResponse"
        )
        self.assert_test(
            response.status_code == 404,
            "Correct HTTP status code (404)"
        )
        
        # Parse response body
        import json
        response_body = json.loads(response.body.decode())
        
        self.assert_test(
            "error" in response_body,
            "Response contains 'error' field"
        )
        self.assert_test(
            response_body["error"] == "Resource not found",
            "Error message matches"
        )
        self.assert_test(
            "error_id" in response_body,
            "Response contains 'error_id' field"
        )
        self.assert_test(
            "timestamp" in response_body,
            "Response contains 'timestamp' field"
        )
        
        # Test 3: Handle generic exception
        print(f"\n{Colors.BLUE}Test 3: Handle Generic Exception{Colors.RESET}")
        request = MockRequest(method="POST", path="/test/error")
        generic_exc = ValueError("Invalid input value")
        
        response = await handler.handle_error(request, generic_exc)
        
        self.assert_test(
            isinstance(response, JSONResponse),
            "Returns JSONResponse for generic exception"
        )
        self.assert_test(
            response.status_code == 500,
            "Returns 500 for generic exception"
        )
        
        response_body = json.loads(response.body.decode())
        
        self.assert_test(
            response_body["error"] == "An internal server error occurred",
            "Generic error message returned (no internal details exposed)"
        )
        self.assert_test(
            "error_id" in response_body,
            "Generic error has error_id"
        )
        
        # Test 4: Error ID format
        print(f"\n{Colors.BLUE}Test 4: Error ID Format{Colors.RESET}")
        error_id = response_body["error_id"]
        
        self.assert_test(
            len(error_id) > 15,
            f"Error ID has correct format (length > 15): {error_id}"
        )
        self.assert_test(
            "_" in error_id,
            "Error ID contains underscores"
        )
        
        # Test 5: Timestamp format
        print(f"\n{Colors.BLUE}Test 5: Timestamp Format{Colors.RESET}")
        timestamp = response_body["timestamp"]
        
        try:
            parsed = datetime.fromisoformat(timestamp)
            timestamp_valid = True
        except:
            timestamp_valid = False
        
        self.assert_test(
            timestamp_valid,
            f"Timestamp is valid ISO format: {timestamp}"
        )
        
        # Test 6: Different HTTP exceptions
        print(f"\n{Colors.BLUE}Test 6: Different HTTP Status Codes{Colors.RESET}")
        
        test_cases = [
            (400, "Bad Request"),
            (401, "Unauthorized"),
            (403, "Forbidden"),
            (422, "Validation Error")
        ]
        
        for status_code, detail in test_cases:
            exc = HTTPException(status_code=status_code, detail=detail)
            resp = await handler.handle_error(MockRequest(), exc)
            
            self.assert_test(
                resp.status_code == status_code,
                f"Handles {status_code} correctly"
            )
    
    async def test_request_logger(self):
        """Test RequestLogger class"""
        self.print_section("Testing RequestLogger")
        
        # Test 1: RequestLogger initialization
        print(f"{Colors.BLUE}Test 1: RequestLogger Initialization{Colors.RESET}")
        logger = RequestLogger()
        
        self.assert_test(
            logger is not None,
            "RequestLogger instance created"
        )
        self.assert_test(
            logger.logger is not None,
            "Logger initialized"
        )
        self.assert_test(
            logger.logger.name == "api_requests",
            "Logger has correct name ('api_requests')"
        )
        
        # Test 2: Log request
        print(f"\n{Colors.BLUE}Test 2: Log Request{Colors.RESET}")
        
        # Capture log output
        log_capture = StringIO()
        log_handler = logging.StreamHandler(log_capture)
        log_handler.setLevel(logging.INFO)
        logger.logger.addHandler(log_handler)
        logger.logger.setLevel(logging.INFO)
        
        request = MockRequest(method="POST", path="/api/sessions", client_host="192.168.1.100")
        await logger.log_request(request)
        
        log_output = log_capture.getvalue()
        
        self.assert_test(
            "POST" in log_output,
            "Log contains request method"
        )
        self.assert_test(
            "/api/sessions" in log_output,
            "Log contains request path"
        )
        self.assert_test(
            "192.168.1.100" in log_output,
            "Log contains client IP"
        )
        
        # Test 3: Log response
        print(f"\n{Colors.BLUE}Test 3: Log Response{Colors.RESET}")
        
        log_capture.truncate(0)
        log_capture.seek(0)
        
        request = MockRequest(method="GET", path="/api/slots")
        await logger.log_response(request, response_time=0.125, status_code=200)
        
        log_output = log_capture.getvalue()
        
        self.assert_test(
            "GET" in log_output,
            "Response log contains method"
        )
        self.assert_test(
            "/api/slots" in log_output,
            "Response log contains path"
        )
        self.assert_test(
            "200" in log_output,
            "Response log contains status code"
        )
        self.assert_test(
            "0.125" in log_output,
            "Response log contains response time"
        )
        
        # Test 4: Different request methods
        print(f"\n{Colors.BLUE}Test 4: Different Request Methods{Colors.RESET}")
        
        methods = ["GET", "POST", "PUT", "DELETE", "PATCH"]
        
        for method in methods:
            log_capture.truncate(0)
            log_capture.seek(0)
            
            req = MockRequest(method=method, path="/test")
            await logger.log_request(req)
            
            log_out = log_capture.getvalue()
            
            self.assert_test(
                method in log_out,
                f"Logs {method} requests"
            )
        
        # Test 5: Request without client (edge case)
        print(f"\n{Colors.BLUE}Test 5: Request Without Client{Colors.RESET}")
        
        # Create request without client
        class RequestNoClient:
            def __init__(self):
                self.method = "GET"
                self.url = MockURL("/test")
                self.client = None
        
        log_capture.truncate(0)
        log_capture.seek(0)
        
        req_no_client = RequestNoClient()
        await logger.log_request(req_no_client)
        
        log_out = log_capture.getvalue()
        
        self.assert_test(
            "unknown" in log_out or "GET" in log_out,
            "Handles request without client gracefully"
        )
        
        # Cleanup
        logger.logger.removeHandler(log_handler)
    
    async def test_logging_integration(self):
        """Test logging integration and file handling"""
        self.print_section("Testing Logging Integration")
        
        print(f"{Colors.BLUE}Test 1: Log File Configuration{Colors.RESET}")
        
        # Create temporary log file for testing
        with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.log') as tmp:
            tmp_log_path = tmp.name
        
        # Configure logging to use temp file
        test_logger = logging.getLogger('middleware_test')
        test_handler = logging.FileHandler(tmp_log_path)
        test_handler.setLevel(logging.INFO)
        formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
        test_handler.setFormatter(formatter)
        test_logger.addHandler(test_handler)
        test_logger.setLevel(logging.INFO)
        
        # Write test log
        test_logger.info("Test log message")
        test_logger.error("Test error message")
        test_handler.flush()
        
        # Read log file
        with open(tmp_log_path, 'r') as f:
            log_content = f.read()
        
        self.assert_test(
            "Test log message" in log_content,
            "INFO log written to file"
        )
        self.assert_test(
            "Test error message" in log_content,
            "ERROR log written to file"
        )
        self.assert_test(
            "INFO" in log_content and "ERROR" in log_content,
            "Log levels included in output"
        )
        
        # Cleanup
        test_logger.removeHandler(test_handler)
        test_handler.close()
        
        import os
        try:
            os.unlink(tmp_log_path)
        except:
            pass
        
        print(f"\n{Colors.BLUE}Test 2: Multiple Log Handlers{Colors.RESET}")
        
        handler = ErrorHandler()
        
        # Check that logger has handlers
        has_handlers = len(logging.getLogger().handlers) > 0
        
        self.assert_test(
            has_handlers,
            "Root logger has handlers configured"
        )
    
    def print_summary(self):
        """Print test summary"""
        self.print_header("Test Summary")
        
        total = self.passed + self.failed
        success_rate = (self.passed / total * 100) if total > 0 else 0
        
        print(f"\n{Colors.BOLD}Results:{Colors.RESET}")
        print(f"   {Colors.GREEN}✅ Passed: {self.passed}{Colors.RESET}")
        print(f"   {Colors.RED}❌ Failed: {self.failed}{Colors.RESET}")
        print(f"   {Colors.CYAN}📊 Success Rate: {success_rate:.1f}%{Colors.RESET}")
        print(f"   {Colors.CYAN}📋 Total Tests: {total}{Colors.RESET}")
        
        if self.failed > 0:
            print(f"\n{Colors.RED}{Colors.BOLD}Failed Tests:{Colors.RESET}")
            for test_name, error_msg in self.errors:
                print(f"   {Colors.RED}❌{Colors.RESET} {test_name}")
                if error_msg:
                    print(f"      {Colors.YELLOW}{error_msg}{Colors.RESET}")
        
        print(f"\n{Colors.BOLD}{'='*70}{Colors.RESET}\n")
        
        if self.failed == 0:
            print(f"{Colors.GREEN}{Colors.BOLD}🎉 ALL TESTS PASSED!{Colors.RESET}\n")
        else:
            print(f"\n{Colors.YELLOW}{Colors.BOLD}⚠️  Some tests failed. Please review.{Colors.RESET}\n")
    
    async def run_all_tests(self):
        """Run all middleware tests"""
        self.print_header("Middleware Testing Suite")
        
        try:
            # Run tests
            await self.test_error_handler()
            await self.test_request_logger()
            await self.test_logging_integration()
            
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
    tester = MiddlewareTester()
    success = asyncio.run(tester.run_all_tests())
    
    print(f"\n{Colors.BOLD}{'='*70}{Colors.RESET}\n")
    
    return 0 if success else 1


if __name__ == "__main__":
    exit(main())
