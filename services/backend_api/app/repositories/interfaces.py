# Repository Interfaces - Following Repository Pattern
from abc import ABC, abstractmethod
from typing import List, Optional
from datetime import datetime
from ..domain.models import (
    ChatMessage, TelegramChat, AnomalyAlert, TheftAlert, Camera, SecurityInfo
)

from ..domain.models import Session, ParkingSlot


class ISessionRepository(ABC):
    """Repository interface for Session aggregate"""
    
    @abstractmethod
    async def create(self, session: Session) -> Session:
        """Create a new session"""
        pass
    
    @abstractmethod
    async def get_by_id(self, session_id: str) -> Optional[Session]:
        """Get session by ID"""
        pass
    
    @abstractmethod
    async def update(self, session: Session) -> Session:
        """Update existing session"""
        pass
    
    @abstractmethod
    async def delete(self, session_id: str) -> bool:
        """Delete session"""
        pass
    
    @abstractmethod
    async def get_active_sessions(self) -> List[Session]:
        """Get all active sessions"""
        pass

    @abstractmethod
    async def get_today_session_by_plate(self, plate_text: str) -> Optional[Session]:
        """Get the most recent session for a given vehicle plate that started today."""
        pass


class IParkingSlotRepository(ABC):
    """Repository interface for ParkingSlot entity"""
    
    @abstractmethod
    async def get_by_id(self, slot_id: str) -> Optional[ParkingSlot]:
        """Get slot by ID"""
        pass
    
    @abstractmethod
    async def get_all_slots(self) -> List[ParkingSlot]:
        """Get all parking slots"""
        pass
    
    @abstractmethod
    async def get_available_slots(self, requires_accessibility: bool = False,
                                requires_ev_charging: bool = False) -> List[ParkingSlot]:
        """Get available slots matching requirements"""
        pass
    
    @abstractmethod
    async def update(self, slot: ParkingSlot) -> ParkingSlot:
        """Update slot"""
        pass
    
    @abstractmethod
    async def create_slots(self, slots: List[ParkingSlot]) -> List[ParkingSlot]:
        """Create multiple slots"""
        pass


class IChatRepository(ABC):
    """Repository interface for Telegram chat storage in MongoDB."""

    @abstractmethod
    async def add_message(self, telegram_user_id: str, session_id: str, role: str, message: str, ts: Optional[datetime] = None) -> None:
        pass

    @abstractmethod
    async def get_session_messages(self, telegram_user_id: str, session_id: str) -> List[ChatMessage]:
        pass

    @abstractmethod
    async def get_chats(self, telegram_user_id: str) -> TelegramChat:
        pass


class IAnomalyRepository(ABC):
    """Repository interface for anomaly alerts in PostgreSQL."""

    @abstractmethod
    async def create_anomaly(self, anomaly_id: str, anomaly_name: str, ts: Optional[datetime] = None, details: Optional[str] = None) -> None:
        pass

    @abstractmethod
    async def get_anomaly(self, anomaly_id: str) -> Optional[AnomalyAlert]:
        pass

    @abstractmethod
    async def list_anomalies(self, limit: int = 100) -> List[AnomalyAlert]:
        pass


class ITheftRepository(ABC):
    """Repository interface for theft alerts in PostgreSQL."""

    @abstractmethod
    async def create_theft(
        self,
        theft_id: str,
        face_ids: List[str],
        camera_id: Optional[str],
        ts: Optional[datetime] = None,
        vehicle_id: Optional[str] = None,
        ensure_anomaly: bool = True,
        anomaly_name: str = "theft",
        details: Optional[str] = None,
    ) -> None:
        pass

    @abstractmethod
    async def get_theft(self, theft_id: str) -> Optional[TheftAlert]:
        pass


class ICameraRepository(ABC):
    """Repository interface for cameras in PostgreSQL."""

    @abstractmethod
    async def upsert_camera(self, camera_id: str, location: Optional[str], access_url: Optional[str], camera_type: Optional[str]) -> None:
        pass

    @abstractmethod
    async def get_camera(self, camera_id: str) -> Optional[Camera]:
        pass

    @abstractmethod
    async def list_cameras(self) -> List[Camera]:
        pass


class ISecurityRepository(ABC):
    """Repository interface for security info in PostgreSQL."""

    @abstractmethod
    async def upsert_security(self, security_email: str, security_name: Optional[str]) -> None:
        pass

    @abstractmethod
    async def get_security(self, security_email: str) -> Optional[SecurityInfo]:
        pass

    @abstractmethod
    async def list_security(self) -> List[SecurityInfo]:
        pass