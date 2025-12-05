# Domain Models - Core business entities following DDD
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import List, Optional, Dict, Any
from enum import Enum
import uuid


class SessionStatus(Enum):
    CREATED = "created"
    TELEGRAM_LINKED = "telegram_linked"
    ALLOCATED = "allocated"
    PARKED = "parked"
    EXITING = "exiting"
    COMPLETED = "completed"


class SlotStatus(Enum):
    AVAILABLE = "available"
    ASSIGNED = "assigned"
    OCCUPIED = "occupied"
    MAINTENANCE = "maintenance"

class Currency(Enum):
    """Supported currencies for monetary values"""
    INR = "INR"
    USD = "USD"
    EUR = "EUR"
    GBP = "GBP"
    JPY = "JPY"
    AUD = "AUD"
    CAD = "CAD"
    AED = "AED"

class ChatRole(Enum):
    USER = "user"
    BOT = "bot"



@dataclass
class ValueObject:
    """Base class for value objects - immutable objects defined by their attributes"""
    pass


@dataclass(frozen=True)
class PlateNumber:
    text: str
    
    def __post_init__(self):
        if not self.text or len(self.text.strip()) < 3:
            raise ValueError("Plate number must be at least 3 characters")
        object.__setattr__(self, 'text', self.text.upper().strip())


@dataclass(frozen=True)
class FaceId:
    identifier: str
    
    def __post_init__(self):
        if not self.identifier or len(self.identifier.strip()) == 0:
            raise ValueError("Face ID cannot be empty")





@dataclass(frozen=True)
class Money:
    amount_cents: int
    currency: Currency = Currency.INR
    
    def __post_init__(self):
        if self.amount_cents < 0:
            raise ValueError("Amount cannot be negative")
        # Normalize/validate currency: accept Enum, string, or None (defaults to INR)
        if self.currency is None:
            object.__setattr__(self, 'currency', Currency.INR)
        elif isinstance(self.currency, str):
            try:
                object.__setattr__(self, 'currency', Currency(self.currency))
            except ValueError as e:
                raise ValueError(f"Unsupported currency: {self.currency}") from e
        elif not isinstance(self.currency, Currency):
            raise ValueError("currency must be a Currency enum or string like 'INR'")
        
    @property
    def amount_units(self) -> float:
        return self.amount_cents / 100
    
    def __str__(self) -> str:
        return f"{self.amount_units:.2f} {self.currency.value}"


# -----------------------------
# Additional domain data models
# -----------------------------




@dataclass(frozen=True)
class ChatMessage:
    role: ChatRole
    message: str
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class SessionChat:
    session_id: str
    messages: List[ChatMessage] = field(default_factory=list)


@dataclass
class TelegramChat:
    telegram_user_id: str
    sessions: List[SessionChat] = field(default_factory=list)


@dataclass(frozen=True)
class AnomalyAlert:
    anomaly_id: str
    anomaly_name: str
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    anomaly_details: Optional[str] = None


@dataclass(frozen=True)
class TheftAlert:
    theft_id: str
    face_ids: List[str]
    camera_id: Optional[str]
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    vehicle_id: Optional[str] = None


@dataclass(frozen=True)
class Camera:
    camera_id: str
    location: Optional[str] = None
    access_url: Optional[str] = None
    camera_type: Optional[str] = None


@dataclass(frozen=True)
class SecurityInfo:
    security_email: str
    security_name: Optional[str] = None


@dataclass(frozen=True)
class VehicleInfo:
    vehicle_id: str
    session_id: Optional[str] = None
    vehicle_plate_number: Optional[str] = None
    vehicle_description: Optional[str] = None


@dataclass(frozen=True)
class Payment:
    payment_id: str
    amount: Money
    transaction_id: Optional[str] = None
    payment_timestamp: Optional[datetime] = None


@dataclass
class Session:
    """Aggregate root for parking session"""
    session_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    plate_number: Optional[PlateNumber] = None
    driver_face_id: Optional[FaceId] = None
    start_timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    end_timestamp: Optional[datetime] = None  # Added end_timestamp field to match database schema
    status: SessionStatus = SessionStatus.CREATED
    telegram_user_id: Optional[str] = None
    slot_id: Optional[str] = None
    allowed_faces: List[FaceId] = field(default_factory=list)
    billing_amount: Optional[Money] = None
    is_paid: bool = False
    
    def link_telegram(self, user_id: str) -> None:
        if self.status != SessionStatus.CREATED:
            raise ValueError("Can only link telegram to newly created sessions")
        self.telegram_user_id = user_id
        self.status = SessionStatus.TELEGRAM_LINKED
    
    def assign_slot(self, slot_id: str) -> None:
        if self.status not in [SessionStatus.CREATED, SessionStatus.TELEGRAM_LINKED]:
            raise ValueError("Invalid session status for slot assignment")
        self.slot_id = slot_id
        self.status = SessionStatus.ALLOCATED
    
    def mark_parked(self) -> None:
        if self.status != SessionStatus.ALLOCATED:
            raise ValueError("Can only mark allocated sessions as parked")
        self.status = SessionStatus.PARKED
    
    def add_authorized_face(self, face_id: FaceId) -> None:
        if face_id not in self.allowed_faces:
            self.allowed_faces.append(face_id)
    
    def start_exit(self, billing_amount: Money) -> None:
        if self.status != SessionStatus.PARKED:
            raise ValueError("Can only start exit from parked sessions")
        self.billing_amount = billing_amount
        self.status = SessionStatus.EXITING
    
    def is_face_authorized(self, face_id: FaceId) -> bool:
        return (self.driver_face_id == face_id or 
                face_id in self.allowed_faces)
    
    def complete_payment(self) -> None:
        if self.status != SessionStatus.EXITING:
            raise ValueError("Can only complete payment for exiting sessions")
        self.is_paid = True
        self.end_timestamp = datetime.now(timezone.utc)  # Set end timestamp when completing
        self.status = SessionStatus.COMPLETED


@dataclass
class ParkingSlot:
    """Entity for parking slot"""
    slot_id: str
    status: SlotStatus = SlotStatus.AVAILABLE
    assigned_session_id: Optional[str] = None
    location: Optional[str] = None
    floor: Optional[str] = None  # Added floor field to match database schema
    is_accessible: bool = False
    has_ev_charging: bool = False
    
    def assign_to_session(self, session_id: str) -> None:
        if self.status != SlotStatus.AVAILABLE:
            raise ValueError(f"Slot {self.slot_id} is not available")
        self.assigned_session_id = session_id
        self.status = SlotStatus.ASSIGNED
    
    def mark_occupied(self) -> None:
        if self.status != SlotStatus.ASSIGNED:
            raise ValueError(f"Slot {self.slot_id} is not assigned")
        self.status = SlotStatus.OCCUPIED
    
    def mark_available(self) -> None:
        self.assigned_session_id = None
        self.status = SlotStatus.AVAILABLE
    
    def is_suitable_for_requirements(self, requires_accessibility: bool = False, 
                                   requires_ev_charging: bool = False) -> bool:
        if requires_accessibility and not self.is_accessible:
            return False
        if requires_ev_charging and not self.has_ev_charging:
            return False
        return True