"""Interfaces for the Allocation Service."""

from __future__ import annotations
from abc import ABC, abstractmethod
from typing import Optional


class IAllocationService(ABC):
    """Interface for managing parking lot allocations."""

    @abstractmethod
    def allocate_lot(self, session_id: str) -> Optional[str]:
        """
        Finds the first empty parking lot, assigns the session, and returns the lot ID.

        Args:
            session_id: The unique session identifier for the vehicle.

        Returns:
            The parking lot ID if a lot is successfully allocated, otherwise None.
        """
        raise NotImplementedError

    @abstractmethod
    def parked(self, session_id: str) -> None:
        """
        Marks the parking lot associated with the session as 'occupied'.

        Args:
            session_id: The unique session identifier for the vehicle.
        """
        raise NotImplementedError

    @abstractmethod
    def left(self, session_id: str) -> None:
        """
        Marks the parking lot associated with the session as 'available' and clears the session.

        Args:
            session_id: The unique session identifier for the vehicle.
        """
        raise NotImplementedError
