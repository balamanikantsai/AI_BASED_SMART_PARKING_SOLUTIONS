# Observer Pattern for event handling
from abc import ABC, abstractmethod
from typing import List, Dict, Type
from ..domain.events import DomainEvent


class IEventObserver(ABC):
    """Observer interface for domain events"""
    
    @abstractmethod
    async def handle(self, event: DomainEvent) -> None:
        """Handle a domain event"""
        pass


class EventPublisher:
    """Event publisher implementing Observer pattern"""
    
    def __init__(self):
        self._observers: Dict[Type[DomainEvent], List[IEventObserver]] = {}
    
    def subscribe(self, event_type: Type[DomainEvent], observer: IEventObserver) -> None:
        """Subscribe observer to event type"""
        if event_type not in self._observers:
            self._observers[event_type] = []
        self._observers[event_type].append(observer)
    
    def unsubscribe(self, event_type: Type[DomainEvent], observer: IEventObserver) -> None:
        """Unsubscribe observer from event type"""
        if event_type in self._observers:
            self._observers[event_type].remove(observer)
    
    async def publish(self, event: DomainEvent) -> None:
        """Publish event to all subscribers"""
        event_type = type(event)
        if event_type in self._observers:
            for observer in self._observers[event_type]:
                await observer.handle(event)


# Event Handlers implementing Observer pattern
class TelegramNotificationHandler(IEventObserver):
    """Handle events by sending Telegram notifications"""
    
    def __init__(self, telegram_service):
        self._telegram_service = telegram_service
    
    async def handle(self, event: DomainEvent) -> None:
        from ..domain.events import (
            SlotAssignedEvent, UnauthorizedFaceDetectedEvent, 
            ExitInitiatedEvent, PaymentCompletedEvent
        )
        
        if isinstance(event, SlotAssignedEvent):
            # Would get telegram_user_id from session
            await self._telegram_service.send_notification(
                "user_id", f"Your slot {event.slot_id} has been assigned!"
            )
        elif isinstance(event, UnauthorizedFaceDetectedEvent):
            await self._telegram_service.send_notification(
                "user_id", f"Security Alert: Unauthorized person detected near your vehicle!"
            )
        elif isinstance(event, ExitInitiatedEvent):
            await self._telegram_service.send_notification(
                "user_id", f"Parking fee: {event.billing_amount}. Please pay to exit."
            )


class SecurityMonitoringHandler(IEventObserver):
    """Handle security-related events"""
    
    async def handle(self, event: DomainEvent) -> None:
        from ..domain.events import UnauthorizedFaceDetectedEvent
        
        if isinstance(event, UnauthorizedFaceDetectedEvent):
            # Log security breach
            print(f"[SECURITY] Unauthorized access attempt at slot {event.slot_id}")
            # Could trigger camera recording, alert security team, etc.


class AuditLogHandler(IEventObserver):
    """Handle events by logging them for audit purposes"""
    
    async def handle(self, event: DomainEvent) -> None:
        # Log all events for audit trail
        print(f"[AUDIT] {event.__class__.__name__}: {event.__dict__}")