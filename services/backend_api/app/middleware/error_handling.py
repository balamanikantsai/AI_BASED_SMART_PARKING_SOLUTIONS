# Error handling middleware and logging configuration
import logging
import traceback
from datetime import datetime
from typing import Dict, Any
from fastapi import Request, HTTPException
from fastapi.responses import JSONResponse


class ErrorHandler:
    """Centralized error handling with proper logging"""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self._setup_logging()
    
    def _setup_logging(self):
        """Setup logging configuration"""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler('parking_system.log'),
                logging.StreamHandler()
            ]
        )
    
    async def handle_error(self, request: Request, exc: Exception) -> JSONResponse:
        """Handle unexpected errors"""
        error_id = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        
        error_details = {
            "error_id": error_id,
            "timestamp": datetime.now().isoformat(),
            "path": str(request.url),
            "method": request.method,
            "error_type": exc.__class__.__name__,
            "message": str(exc)
        }
        
        # Log full traceback for debugging
        self.logger.error(
            f"Error {error_id}: {exc.__class__.__name__} - {str(exc)}\n"
            f"Traceback: {traceback.format_exc()}"
        )
        
        # Return user-friendly error
        if isinstance(exc, HTTPException):
            return JSONResponse(
                status_code=exc.status_code,
                content={
                    "error": exc.detail,
                    "error_id": error_id,
                    "timestamp": error_details["timestamp"]
                }
            )
        
        # For unexpected errors, don't expose internal details
        return JSONResponse(
            status_code=500,
            content={
                "error": "An internal server error occurred",
                "error_id": error_id,
                "timestamp": error_details["timestamp"]
            }
        )


class RequestLogger:
    """Log all API requests for audit and debugging"""
    
    def __init__(self):
        self.logger = logging.getLogger('api_requests')
    
    async def log_request(self, request: Request) -> None:
        """Log incoming request"""
        self.logger.info(
            f"{request.method} {request.url} - "
            f"Client: {request.client.host if request.client else 'unknown'}"
        )
    
    async def log_response(self, request: Request, response_time: float, status_code: int) -> None:
        """Log response details"""
        self.logger.info(
            f"{request.method} {request.url} - "
            f"Status: {status_code} - "
            f"Time: {response_time:.3f}s"
        )