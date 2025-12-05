# Domain Events - Events that occur in the domain

from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict
from abc import ABC, abstractmethod

from .models import FaceId, PlateNumber, Money


@dataclass
class DomainEvent(ABC):
    """Base class for all domain events"""
    occurred_at: datetime
    event_id: str
    
    def __post_init__(self):
        if not self.occurred_at:
            object.__setattr__(self, 'occurred_at', datetime.now(timezone.utc))


@dataclass
class VehicleEnteredEvent(DomainEvent):
    session_id: str
    plate_number: PlateNumber
    driver_face_id: FaceId


@dataclass
class TelegramLinkedEvent(DomainEvent):
    session_id: str
    telegram_user_id: str


@dataclass
class SlotAssignedEvent(DomainEvent):
    session_id: str
    slot_id: str


@dataclass
class SlotOccupiedEvent(DomainEvent):
    slot_id: str
    session_id: str


@dataclass
class UnauthorizedFaceDetectedEvent(DomainEvent):
    slot_id: str
    session_id: str
    detected_face_id: FaceId


@dataclass
class ExitInitiatedEvent(DomainEvent):
    session_id: str
    billing_amount: Money


@dataclass
class PaymentCompletedEvent(DomainEvent):
    session_id: str
    amount_paid: Money


@dataclass
class SessionCompletedEvent(DomainEvent):
    session_id: str
    duration_minutes: int
    total_amount: Money