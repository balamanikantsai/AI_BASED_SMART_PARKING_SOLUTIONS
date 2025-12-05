# Custom Exceptions following proper error handling patterns
class ParkingSystemException(Exception):
    """Base exception for parking system"""
    
    def __init__(self, message: str, error_code: str = None):
        super().__init__(message)
        self.message = message
        self.error_code = error_code or self.__class__.__name__


class SessionNotFoundException(ParkingSystemException):
    """Raised when session is not found"""
    
    def __init__(self, session_id: str):
        super().__init__(f"Session {session_id} not found", "SESSION_NOT_FOUND")
        self.session_id = session_id


class SlotNotFoundException(ParkingSystemException):
    """Raised when slot is not found"""
    
    def __init__(self, slot_id: str):
        super().__init__(f"Slot {slot_id} not found", "SLOT_NOT_FOUND")
        self.slot_id = slot_id


class SlotNotAvailableException(ParkingSystemException):
    """Raised when slot is not available for allocation"""
    
    def __init__(self, slot_id: str = None):
        message = f"Slot {slot_id} is not available" if slot_id else "No slots available"
        super().__init__(message, "SLOT_NOT_AVAILABLE")
        self.slot_id = slot_id


class InvalidSessionStateException(ParkingSystemException):
    """Raised when operation is invalid for current session state"""
    
    def __init__(self, session_id: str, current_state: str, operation: str):
        super().__init__(
            f"Cannot perform {operation} on session {session_id} in state {current_state}",
            "INVALID_SESSION_STATE"
        )
        self.session_id = session_id
        self.current_state = current_state
        self.operation = operation


class PaymentFailedException(ParkingSystemException):
    """Raised when payment processing fails"""
    
    def __init__(self, session_id: str, reason: str):
        super().__init__(f"Payment failed for session {session_id}: {reason}", "PAYMENT_FAILED")
        self.session_id = session_id
        self.reason = reason


class SecurityViolationException(ParkingSystemException):
    """Raised when security violation is detected"""
    
    def __init__(self, slot_id: str, violation_type: str):
        super().__init__(f"Security violation at slot {slot_id}: {violation_type}", "SECURITY_VIOLATION")
        self.slot_id = slot_id
        self.violation_type = violation_type


class ValidationException(ParkingSystemException):
    """Raised when validation fails"""
    
    def __init__(self, field: str, value: str, reason: str):
        super().__init__(f"Validation failed for {field}='{value}': {reason}", "VALIDATION_ERROR")
        self.field = field
        self.value = value
        self.reason = reason