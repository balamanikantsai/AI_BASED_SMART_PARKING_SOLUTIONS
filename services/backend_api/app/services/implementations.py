# Service Implementations following Single Responsibility Principle
from typing import List, Optional, Tuple
from datetime import datetime, timezone
import psycopg2

from ..repositories.interfaces import ISessionRepository, IParkingSlotRepository
from ..domain.models import Session, ParkingSlot, PlateNumber, FaceId, Money, SessionStatus, SlotStatus
from .interfaces import (
    IEntryService, ITelegramService, IAllocationService, 
    ISecurityService, IBillingService, IPaymentService, IValidationService
)
from .strategies import ISlotAllocationStrategy


class EntryService(IEntryService):
    """Service for handling vehicle entry"""
    
    def __init__(self, session_repo: ISessionRepository):
        self._session_repo = session_repo
    
    async def process_entry(self, plate_number: PlateNumber, driver_face_id: FaceId) -> Tuple[Session, str]:
        session = Session(
            plate_number=plate_number,
            driver_face_id=driver_face_id
        )
        
        created_session = await self._session_repo.create(session)
        qr_payload = f"parking://connect?session={created_session.session_id}"
        
        return created_session, qr_payload


class TelegramService(ITelegramService):
    """Service for Telegram integration"""
    
    def __init__(self, session_repo: ISessionRepository):
        self._session_repo = session_repo
    
    async def link_session(self, session_id: str, telegram_user_id: str) -> bool:
        session = await self._session_repo.get_by_id(session_id)
        if not session:
            return False
        
        try:
            session.link_telegram(telegram_user_id)
            await self._session_repo.update(session)
            return True
        except ValueError:
            return False
    
    async def send_notification(self, telegram_user_id: str, message: str) -> bool:
        # Stub implementation - would integrate with actual Telegram Bot API
        print(f"[TELEGRAM] Sending to {telegram_user_id}: {message}")
        return True


class AllocationService(IAllocationService):
    """Service for slot allocation using direct SQL queries"""
    
    def __init__(self, db_url: str):
        self.db_url = db_url
    
    def allocate_slot(self, session_id: int) -> Optional[str]:
        """
        Finds the first available parking slot, assigns it to the session,
        and returns the slot_id in a single atomic transaction.
        
        Args:
            session_id: The numeric session ID from the sessions table
            
        Returns:
            The slot_id (TEXT) of the allocated slot, or None if no slots available
        """
        sql = """
            UPDATE parking_slot
            SET 
                status = 'assigned',
                assigned_session_id = %(session_id)s
            WHERE slot_id = (
                SELECT slot_id
                FROM parking_slot
                WHERE status = 'available'
                ORDER BY slot_id
                LIMIT 1
                FOR UPDATE SKIP LOCKED
            )
            RETURNING slot_id;
        """
        try:
            with psycopg2.connect(self.db_url) as conn:
                with conn.cursor() as cur:
                    cur.execute(sql, {"session_id": session_id})
                    result = cur.fetchone()
                    conn.commit()
                    if result:
                        return result[0]
                    return None
        except (psycopg2.Error, Exception) as e:
            print(f"Database error during slot allocation: {e}")
            return None


class SecurityService(ISecurityService):
    """Service for security monitoring"""
    
    def __init__(self, session_repo: ISessionRepository):
        self._session_repo = session_repo
    
    async def register_authorized_faces(self, session_id: str, face_ids: List[FaceId]) -> bool:
        session = await self._session_repo.get_by_id(session_id)
        if not session:
            return False
        
        for face_id in face_ids:
            session.add_authorized_face(face_id)
        
        await self._session_repo.update(session)
        return True
    
    async def verify_face_authorization(self, session_id: str, face_id: FaceId) -> Tuple[bool, bool]:
        session = await self._session_repo.get_by_id(session_id)
        if not session:
            return False, False
        
        is_authorized = session.is_face_authorized(face_id)
        requires_approval = not is_authorized
        
        return is_authorized, requires_approval
    
    async def detect_security_breach(self, slot_id: str, detected_face_id: FaceId) -> bool:
        # Find session for this slot
        sessions = await self._session_repo.get_active_sessions()
        session = next((s for s in sessions if s.slot_id == slot_id), None)
        
        if not session:
            return True  # No session found - potential breach
        
        return not session.is_face_authorized(detected_face_id)


class BillingService(IBillingService):
    """Service for billing calculations using Strategy pattern"""
    
    def __init__(self):
        self._hourly_rate_cents = 5000  # 50 INR per hour
    
    async def calculate_parking_fee(self, session: Session) -> Money:
        if not session.start_timestamp:
            return Money(0)
        
        now = datetime.now(timezone.utc)
        elapsed_seconds = (now - session.start_timestamp).total_seconds()
        hours = max(1, int((elapsed_seconds + 3599) // 3600))  # Ceiling to next hour
        
        total_cents = hours * self._hourly_rate_cents
        return Money(total_cents)
    
    async def generate_payment_link(self, session_id: str, amount: Money) -> Tuple[str, str]:
        payee_vpa = "parking@exampleupi"
        note = f"Session%20{session_id}"
        deep_link = (f"upi://pay?pa={payee_vpa}&pn=SmartParking"
                    f"&am={amount.amount_units:.2f}&cu={amount.currency.value}&tn={note}")
        
        return deep_link, deep_link  # QR payload same as deep link for now


class PaymentService(IPaymentService):
    """Service for payment processing"""
    
    def __init__(self, session_repo: ISessionRepository, slot_repo: IParkingSlotRepository):
        self._session_repo = session_repo
        self._slot_repo = slot_repo
    
    async def process_payment(self, session_id: str, payment_status: str) -> bool:
        if payment_status != "success":
            return False
        
        session = await self._session_repo.get_by_id(session_id)
        if not session:
            return False
        
        # Complete payment and free slot
        session.complete_payment()
        await self._session_repo.update(session)
        
        if session.slot_id:
            slot = await self._slot_repo.get_by_id(session.slot_id)
            if slot:
                slot.mark_available()
                await self._slot_repo.update(slot)
        
        return True
    
    async def refund_payment(self, session_id: str, reason: str) -> bool:
        # Stub for refund processing
        print(f"[PAYMENT] Refund requested for session {session_id}: {reason}")
        return True


class ValidationService(IValidationService):
    """Service for various validations"""
    
    def __init__(self, session_repo: ISessionRepository, slot_repo: IParkingSlotRepository):
        self._session_repo = session_repo
        self._slot_repo = slot_repo
    
    async def validate_slot_occupancy(self, slot_id: str, plate_number: PlateNumber) -> Tuple[bool, Optional[str]]:
        slot = await self._slot_repo.get_by_id(slot_id)
        if not slot or not slot.assigned_session_id:
            return False, None
        
        session = await self._session_repo.get_by_id(slot.assigned_session_id)
        if not session or not session.plate_number:
            return False, None
        
        is_correct = session.plate_number.text == plate_number.text
        expected_plate = session.plate_number.text
        
        # Mark slot as occupied if validation successful
        if is_correct and slot.status != SlotStatus.OCCUPIED:
            slot.mark_occupied()
            session.mark_parked()
            await self._slot_repo.update(slot)
            await self._session_repo.update(session)
        
        return is_correct, expected_plate