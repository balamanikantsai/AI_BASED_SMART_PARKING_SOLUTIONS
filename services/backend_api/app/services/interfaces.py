# Service Interfaces - Following Interface Segregation Principle
from abc import ABC, abstractmethod
from typing import List, Optional, Tuple
from ..domain.models import Session, ParkingSlot, PlateNumber, FaceId, Money


class IEntryService(ABC):
    """Service for handling vehicle entry"""
    
    @abstractmethod
    async def process_entry(self, plate_number: PlateNumber, driver_face_id: FaceId) -> Tuple[Session, str]:
        """Process vehicle entry and return session with QR payload"""
        pass


class ITelegramService(ABC):
    """Service for Telegram integration"""
    
    @abstractmethod
    async def link_session(self, session_id: str, telegram_user_id: str) -> bool:
        """Link Telegram user to parking session"""
        pass
    
    @abstractmethod
    async def send_notification(self, telegram_user_id: str, message: str) -> bool:
        """Send notification to user"""
        pass


class IAllocationService(ABC):
    """Service for slot allocation using direct SQL queries"""
    
    @abstractmethod
    def allocate_slot(self, session_id: int) -> Optional[str]:
        """
        Allocate first available slot for session.
        
        Args:
            session_id: Numeric session ID
            
        Returns:
            slot_id (TEXT) of allocated slot, or None if no slots available
        """
        pass


class ISecurityService(ABC):
    """Service for security monitoring"""
    
    @abstractmethod
    async def register_authorized_faces(self, session_id: str, face_ids: List[FaceId]) -> bool:
        """Register authorized faces for a session"""
        pass
    
    @abstractmethod
    async def verify_face_authorization(self, session_id: str, face_id: FaceId) -> Tuple[bool, bool]:
        """Verify if face is authorized. Returns (is_authorized, requires_owner_approval)"""
        pass
    
    @abstractmethod
    async def detect_security_breach(self, slot_id: str, detected_face_id: FaceId) -> bool:
        """Detect if unauthorized person is approaching vehicle"""
        pass


class IBillingService(ABC):
    """Service for billing calculations"""
    
    @abstractmethod
    async def calculate_parking_fee(self, session: Session) -> Money:
        """Calculate parking fee for session"""
        pass
    
    @abstractmethod
    async def generate_payment_link(self, session_id: str, amount: Money) -> Tuple[str, str]:
        """Generate payment QR and deep link"""
        pass


class IPaymentService(ABC):
    """Service for payment processing"""
    
    @abstractmethod
    async def process_payment(self, session_id: str, payment_status: str) -> bool:
        """Process payment confirmation"""
        pass
    
    @abstractmethod
    async def refund_payment(self, session_id: str, reason: str) -> bool:
        """Process refund if needed"""
        pass


class IValidationService(ABC):
    """Service for various validations"""
    
    @abstractmethod
    async def validate_slot_occupancy(self, slot_id: str, plate_number: PlateNumber) -> Tuple[bool, Optional[str]]:
        """Validate if correct vehicle is in slot"""
        pass