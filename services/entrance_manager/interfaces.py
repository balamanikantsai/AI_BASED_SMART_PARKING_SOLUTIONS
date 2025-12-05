from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional, Dict, Any


@dataclass
class EntranceConfig:
    id: str
    camera_url: str
    video_path: Optional[str] = None
    display_port: Optional[int] = None
    boom_gate_id: Optional[str] = None


class ICameraManager(ABC):
    @abstractmethod
    def connect(self) -> None:
        """Establish a persistent connection to the camera (RTSP/IP)."""
        raise NotImplementedError

    @abstractmethod
    def get_current_frame(self):
        """Return current frame as a numpy array (BGR)."""
        raise NotImplementedError

    @abstractmethod
    def record_clip(self, duration_sec: int, output_path: Optional[str] = None) -> str:
        """Record a clip starting now for duration_sec seconds; return file path."""
        raise NotImplementedError

    @abstractmethod
    def release(self) -> None:
        raise NotImplementedError


class IDisplayManager(ABC):
    @abstractmethod
    def show_qr(self, url: str, session_id: int, slot_id: Optional[str]) -> None:
        """Display the QR and allocation info to the user (terminal for now)."""
        raise NotImplementedError


class IBoomGateManager(ABC):
    @abstractmethod
    def raise_barrier(self) -> None:
        raise NotImplementedError

    @abstractmethod
    def lower_barrier(self) -> None:
        raise NotImplementedError

    @abstractmethod
    def open_and_close_after_delay(self, delay_sec: int) -> None:
        """Raise barrier, wait, then lower it."""
        raise NotImplementedError


class IQRGenerator(ABC):
    @abstractmethod
    def generate(self, session_id: int, plate_text: str) -> str:
        """Generate a URL that deep-links to the Telegram bot with a session token."""
        raise NotImplementedError


class IEntranceManager(ABC):
    @abstractmethod
    def load_config(self, path: str) -> None:
        raise NotImplementedError

    @abstractmethod
    async def process_next_vehicle(self, entrance_id: str) -> Dict[str, Any]:
        """Blocking flow: wait for a vehicle stop, ANPR, allocation, save, display QR."""
        raise NotImplementedError


class IAllocationService(ABC):
    @abstractmethod
    def allocate_slot(self, session_id: int) -> Optional[str]:
        """
        Allocates a parking slot for a given session.

        Args:
            session_id: The ID of the session requiring a slot.

        Returns:
            The ID of the allocated slot, or None if no slot is available.
        """
        ...
