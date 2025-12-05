# Strategy Pattern implementations for different allocation strategies
from abc import ABC, abstractmethod
from typing import List
from ..domain.models import Session, ParkingSlot


class ISlotAllocationStrategy(ABC):
    """Strategy interface for slot allocation"""
    
    @abstractmethod
    def choose_slot(self, available_slots: List[ParkingSlot], session: Session) -> ParkingSlot:
        """Choose the best slot from available options"""
        pass


class FirstAvailableStrategy(ISlotAllocationStrategy):
    """Allocate first available slot"""
    
    def choose_slot(self, available_slots: List[ParkingSlot], session: Session) -> ParkingSlot:
        return sorted(available_slots, key=lambda s: s.slot_id)[0]


class ClosestToEntranceStrategy(ISlotAllocationStrategy):
    """Allocate slot closest to entrance (simulated by slot ID for now)"""
    
    def choose_slot(self, available_slots: List[ParkingSlot], session: Session) -> ParkingSlot:
        # Simulate distance by slot ID - A1 is closest
        return min(available_slots, key=lambda s: s.slot_id)


class AccessibilityPriorityStrategy(ISlotAllocationStrategy):
    """Prioritize accessible slots"""
    
    def choose_slot(self, available_slots: List[ParkingSlot], session: Session) -> ParkingSlot:
        # First try accessible slots
        accessible_slots = [s for s in available_slots if s.is_accessible]
        if accessible_slots:
            return sorted(accessible_slots, key=lambda s: s.slot_id)[0]
        
        # Fall back to any available slot
        return sorted(available_slots, key=lambda s: s.slot_id)[0]


class EVChargingPriorityStrategy(ISlotAllocationStrategy):
    """Prioritize EV charging slots"""
    
    def choose_slot(self, available_slots: List[ParkingSlot], session: Session) -> ParkingSlot:
        # First try EV charging slots
        ev_slots = [s for s in available_slots if s.has_ev_charging]
        if ev_slots:
            return sorted(ev_slots, key=lambda s: s.slot_id)[0]
        
        # Fall back to any available slot
        return sorted(available_slots, key=lambda s: s.slot_id)[0]


class OptimalAllocationStrategy(ISlotAllocationStrategy):
    """Smart allocation considering multiple factors"""
    
    def choose_slot(self, available_slots: List[ParkingSlot], session: Session) -> ParkingSlot:
        def score_slot(slot: ParkingSlot) -> float:
            score = 0.0
            
            # Prefer slots closer to entrance (lower slot numbers)
            slot_num = int(slot.slot_id[1:]) if slot.slot_id[1:].isdigit() else 99
            score += (20 - slot_num) * 0.1  # Distance factor
            
            # Bonus for accessible slots
            if slot.is_accessible:
                score += 0.5
            
            # Bonus for EV charging
            if slot.has_ev_charging:
                score += 0.3
            
            return score
        
        return max(available_slots, key=score_slot)